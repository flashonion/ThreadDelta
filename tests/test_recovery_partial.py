"""Codex #70030 distribution after sign-in, using a disposable replacement project."""
from pathlib import Path
import sys
import unittest
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import project_snapshot as ps
import recovery as core
import recovery_audit as audit
import recovery_members as members
import recovery_review as review
import recovery_store as store
from recovery_demo import sample_profile
from test_recovery import edit


class PartialRecovery(unittest.TestCase):
    def test_61_previous_50_present_11_missing_and_5_unaffected(self):
        with sample_profile() as (home, _, baseline, *_):
            root, other = home.parent / "Atlas", home.parent / "Other"
            other.mkdir()
            project = dict(id="other", name="Other", rootPaths=[str(other)])
            ids = [str(uuid.uuid4()) for _ in range(66)]
            present, missing, controls = ids[:50], ids[50:61], ids[61:]
            expected = present + missing
            kept = {tid: dict(projectKind="local", projectId="other") for tid in controls}
            old = dict(id="old", name="Atlas", rootPaths=[str(root)], chatGptBacking={"id": "retired"})
            baseline.write_text(store.encode({
                ps.PROJECTS: {"old": old, "other": project},
                ps.ASSIGNMENTS: {**kept, **{tid: dict(projectKind="local", projectId="old") for tid in expected}},
            }), encoding="utf-8")
            state = {
                ps.PROJECTS: {"demo-desktop": dict(id="demo-desktop", name="Atlas", rootPaths=[str(root)]),
                              "other": project},
                ps.ASSIGNMENTS: kept,
                ps.PROJECTLESS: expected,
                ps.MAPPING: {"local:" + str(home): {"demo-desktop": "demo-server", "other": "other-server"}},
            }
            with edit(home / store.DESKTOP) as db:
                db.executemany("UPDATE settings SET value=? WHERE scope='global' AND key=?",
                               [(store.encode(v), k) for k, v in state.items()])

            # A missing row need not mean lost content. Give one such ID a
            # surviving transcript as an extra control, without inventing a row.
            sessions = home / "sessions"
            sessions.mkdir()
            files = {}
            paths = {tid: sessions / f"rollout-2026-11-25T00-00-00-{tid}.jsonl"
                     for tid in present + controls + missing[:1]}
            for tid, path in paths.items():
                files[path] = b"".join((store.encode(dict(type=kind, message=tid)) + "\n").encode()
                                       for kind in ("user_message", "agent_message"))
                path.write_bytes(files[path])
            with edit(home / store.SERVER) as db:
                db.execute("DELETE FROM threads")
                db.execute("ALTER TABLE threads ADD COLUMN rollout_path TEXT")
                db.execute("INSERT INTO projects VALUES('other-server','Other','{}',1,1,1)")
                db.execute("INSERT INTO project_roots VALUES('other-server',0,?)", (str(other),))
                db.executemany("INSERT INTO threads VALUES(?,?,?,'cli',0,?)", [
                    (tid, "other-server" if tid in controls else None,
                     str(other if tid in controls else root), str(paths[tid])) for tid in present + controls])

            before = ps.snapshot(home)
            initial = members.browse(home)
            self.assertEqual(members.totals(initial)["counts"], dict(unassigned=50, missing=11, both=5))
            free, = [p for p in initial["projects"] if p["kind"] == "unassigned"]
            self.assertEqual({r["id"]: r["status"] for r in free["rows"]},
                             {**dict.fromkeys(present, "unassigned"), **dict.fromkeys(missing, "missing")})
            choices = {c["original"]["id"]: c for c in core.scan(home, baseline)}
            self.assertEqual(choices["other"]["kept"], 5)
            item = choices["old"]
            self.assertEqual((item["target"], item["missing"], item["blocked"]), ("demo-desktop", 11, 0))
            self.assertCountEqual([e["id"] for e in item["entries"] if e["evidence"] == "prior"], present)
            self.assertRaises(core.RecoveryError, review.make_plan, item, expected)
            plan = review.make_plan(item, present)
            preview, = core.preview(home, plan)
            self.assertEqual(preview["pending"], 50)
            self.assertEqual(ps.snapshot(home), before)
            batch = core.apply(home, plan, preview["target"], preview["token"])
            folder = Path(batch["folder"])
            self.assertEqual(ps.snapshot(folder), before)
            self.assertEqual((batch["changed"], core.verify(home, folder)["verified"]), (50, 50))

            after = ps.snapshot(home)
            current = members.browse(home)
            self.assertEqual(members.totals(current)["counts"], dict(both=55, missing=11))
            atlas, = [p for p in current["projects"] if p["name"] == "Atlas"]
            self.assertCountEqual([r["id"] for r in atlas["rows"]], present)
            self.assertEqual(after["desktop"][ps.PROJECTLESS], missing)
            self.assertEqual(after["desktop"][ps.ASSIGNMENTS],
                             {**kept, **{tid: dict(projectKind="local", projectId="demo-desktop") for tid in present}})
            self.assertEqual({r["id"]: r["projectId"] for r in after["server"]["threads"]},
                             {**dict.fromkeys(present, "demo-server"), **dict.fromkeys(controls, "other-server")})
            args = home, "demo-desktop", "demo-server", [str(root)], "\n".join(expected)
            report = audit.check(*args)
            self.assertTrue(report["fileCheck"])
            self.assertEqual((report["total"], report["counts"]["verified"], report["counts"]["missing"],
                              report["extras"]), (61, 50, 11, 0))
            self.assertEqual({r["id"] for r in report["rows"] if r["status"] == "missing"}, set(missing))

            self.assertEqual(core.undo(home, folder)["changed"], 50)
            self.assertEqual(ps.snapshot(home), before)
            self.assertEqual(members.browse(home), initial)
            counts = audit.check(*args)["counts"]
            self.assertEqual((counts["detached"], counts["missing"]), (50, 11))
            self.assertEqual({path: path.read_bytes() for path in sessions.iterdir()}, files)


if __name__ == "__main__":
    unittest.main()
