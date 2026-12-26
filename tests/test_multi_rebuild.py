"""Rebuild three lost projects independently on a disposable 23-project profile."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import project_snapshot as ps
import recovery as core
import recovery_audit as audit
import recovery_review as review
import recovery_store as store
from recovery_demo import sample_profile
from test_recovery import edit


class MultiRebuild(unittest.TestCase):
    def setUp(self):
        sample = sample_profile(missing=True)
        self.home, *_ = sample.__enter__()
        self.addCleanup(sample.__exit__, None, None, None)
        self.host = "local:" + str(self.home)
        self.baseline = self.home.parent / "before-loss.json"
        self.groups, self.projects, self.mapping = {}, {}, {}
        # Synthetic counts from Codex #67678. Use all 294 chats in a real
        # pre-loss export, including unchanged projects, then remove three.
        with edit(self.home / store.SERVER) as db:
            db.execute("DELETE FROM threads")
            for i, size in enumerate([120, 33, 23] + [6] * 18 + [5, 5]):
                key, sid = f"desktop-{i}", f"native-{i}"
                folder = self.home.parent / f"Workspace {i}"
                folder.mkdir()
                ids = self.groups[key] = [f"thread-{i}-{n}" for n in range(size)]
                self.projects[key] = dict(id=key, name=folder.name, rootPaths=[str(folder)])
                self.mapping[key] = sid
                db.execute("INSERT INTO projects VALUES(?,?,'{}',?,1,1)", (sid, folder.name, i))
                db.execute("INSERT INTO project_roots VALUES(?,0,?)", (sid, str(folder)))
                db.execute("INSERT INTO project_idempotency_keys VALUES(?,?,1)", (key, sid))
                db.executemany("INSERT INTO threads VALUES(?,?,?,'cli',?)",
                               [(tid, sid, str(folder), int(n % 5 == 0)) for n, tid in enumerate(ids)])
        self.lost = list(self.groups)[:3]
        self.controls = list(self.groups)[3:]
        self.write_desktop(list(self.groups))
        core.export_snapshot(self.home, self.baseline)
        self.write_desktop(self.controls)
        with edit(self.home / store.SERVER) as db:
            for key in self.lost:
                sid = self.mapping[key]
                db.execute("UPDATE threads SET project_id=NULL WHERE project_id=?", (sid,))
                db.execute("DELETE FROM project_roots WHERE project_id=?", (sid,))
                db.execute("DELETE FROM projects WHERE id=?", (sid,))
            # Leave old creation keys in place as in a partial registration loss.
            self.before = db.execute("SELECT * FROM threads ORDER BY id").fetchall()
            self.original = self.control_records(db)
        self.batches = {}

    def write_desktop(self, active):
        assigned = {tid: dict(projectId=k, projectKind="local") for k in active for tid in self.groups[k]}
        data = {
            ps.PROJECTS: {k: self.projects[k] for k in active},
            ps.MAPPING: {self.host: {k: self.mapping[k] for k in active}},
            ps.ASSIGNMENTS: assigned,
            ps.PROJECTLESS: [tid for k, ids in self.groups.items() if k not in active for tid in ids],
            ps.HOSTS: dict.fromkeys(assigned, "local"),
            "project-order": active,
        }
        with edit(self.home / store.DESKTOP) as db:
            db.executemany("INSERT OR REPLACE INTO settings VALUES('global',?,?)",
                           [(k, store.encode(v)) for k, v in data.items()])

    @staticmethod
    def control_records(db):
        return [db.execute(query).fetchall() for query in (
            "SELECT * FROM projects WHERE id LIKE 'native-%' ORDER BY id",
            "SELECT * FROM project_roots WHERE project_id LIKE 'native-%' ORDER BY project_id",
            "SELECT * FROM project_idempotency_keys WHERE key LIKE 'desktop-%' ORDER BY key",
        )]

    def assert_memberships(self, detached):
        # Derive every expected row from the fixture and chosen destinations,
        # independently of the batch verifier and the read-only inventory.
        pairs = {k: (k, self.mapping[k]) for k in self.controls}
        for k, batch in self.batches.items():
            dest = batch["dest"]
            pairs[k] = dest["target"], dest["server"]
            checked = core.verify(self.home, batch["folder"])
            self.assertEqual(checked["status"], "reverted" if k in detached else "restored")
            report = audit.check(self.home, *pairs[k], self.projects[k]["rootPaths"], "\n".join(self.groups[k]))
            self.assertEqual(report["extras"], 0)
            self.assertEqual(report["counts"]["detached" if k in detached else "verified"], len(self.groups[k]))
        wanted = {tid: pairs[k] for k, ids in self.groups.items() if k not in detached for tid in ids}
        with edit(self.home / store.DESKTOP) as db:
            data = {k: ps.decode(v) for k, v in db.execute("SELECT key,value FROM settings WHERE scope='global'")}
        self.assertEqual(data[ps.ASSIGNMENTS], {
            tid: dict(projectId=pair[0], projectKind="local") for tid, pair in wanted.items()})
        self.assertEqual(data[ps.HOSTS], dict.fromkeys(wanted, "local"))
        self.assertEqual(data[ps.PROJECTLESS], [tid for k in detached for tid in self.groups[k]])
        self.assertEqual(data[ps.MAPPING], {self.host: dict(pairs.values())})
        self.assertEqual(data["project-order"], [p[0] for p in pairs.values()])
        self.assertEqual(set(data[ps.PROJECTS]), set(data["project-order"]))
        for k in self.controls:
            self.assertEqual(data[ps.PROJECTS][k], self.projects[k])
        with edit(self.home / store.SERVER) as db:
            self.assertEqual(self.control_records(db), self.original)
            self.assertEqual(db.execute("SELECT * FROM threads ORDER BY id").fetchall(), [
                (tid, wanted[tid][1] if tid in wanted else None, *metadata) for tid, _, *metadata in self.before])

    def test_separate_rebuilds_and_out_of_order_undo(self):
        self.assertEqual(sum(len(self.groups[k]) for k in self.controls), 118)
        used = set(self.mapping) | set(self.mapping.values())
        for i, key in enumerate(self.lost):
            choices = {item["original"]["id"]: item for item in core.scan(self.home, self.baseline, rebuild=True)}
            self.assertEqual(set(choices), set(self.lost[i:]))
            choice = choices[key]
            self.assertCountEqual([e["id"] for e in choice["entries"]], self.groups[key])
            self.assertTrue(all(e["evidence"] == "prior" for e in choice["entries"]))
            plan = review.make_plan(choice, self.groups[key])
            preview, = core.preview(self.home, plan)
            for new_id in (preview["target"], preview["server"]):
                self.assertNotIn(new_id, used)
                used.add(new_id)
            batch = core.apply(self.home, plan, preview["target"], preview["token"])
            self.assertEqual((batch["verified"], batch["changed"]), (len(self.groups[key]),) * 2)
            self.batches[key] = batch
            self.assert_memberships(self.lost[i + 1:])

        middle = self.lost[1]
        undone = core.undo(self.home, self.batches[middle]["folder"])
        self.assertEqual((undone["status"], undone["changed"]), ("reverted", 33))
        # Undo returns these 33 memberships to the unassigned list. It keeps
        # the new local project and the other two batches still verify.
        self.assert_memberships([middle])


if __name__ == "__main__":
    unittest.main()
