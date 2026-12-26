"""Independent manual membership checks on disposable profiles."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import project_snapshot as ps
import recovery_audit as audit
import recovery_store as store
from recovery_demo import sample_profile
import test_recovery as fixtures


def files(home):
    return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in home.iterdir()}


class ManualAudit(unittest.TestCase):
    def test_39_manually_assigned_without_receipt_and_one_substitution(self):
        with sample_profile() as (home, _, _, ids, controls):
            choice, = audit.targets(home)
            args = home, choice["target"], choice["server"], choice["roots"], "\n".join(ids)
            self.assertEqual(audit.check(*args)["counts"]["detached"], 39)

            def assign(members):
                with fixtures.edit(home / store.DESKTOP) as db:
                    links = {k: dict(projectId=choice["target"], projectKind="local") for k in members}
                    free = [k for k in ids + controls if k not in links]
                    db.executemany("UPDATE settings SET value=? WHERE key=?",
                                   [(store.encode(links), ps.ASSIGNMENTS), (store.encode(free), ps.PROJECTLESS)])
                with fixtures.edit(home / store.SERVER) as db:
                    db.execute("UPDATE threads SET project_id=NULL")
                    db.executemany("UPDATE threads SET project_id=? WHERE id=?",
                                   [(choice["server"], k) for k in members])

            assign(ids)
            before = files(home)
            report = audit.check(*args)
            self.assertEqual((report["total"], report["counts"]["verified"], report["extras"]), (39, 39, 0))
            self.assertFalse(report["fileCheck"])
            self.assertEqual(files(home), before)
            assign(ids[:-1] + controls[:1])
            report = audit.check(*args)
            self.assertEqual((report["counts"]["verified"], report["counts"]["detached"], report["extras"]),
                             (38, 1, 1))
            self.assertEqual(report["rows"][-1], dict(id=ids[-1], status="detached"))
            self.assertNotIn(controls[0], str(report))
            self.assertFalse((home / store.VAULT).exists())


class Audit(unittest.TestCase):
    def setUp(self):
        self.f = f = fixtures.Batch()
        self.addCleanup(f.doCleanups)
        f.setUp()
        self.args = f.home, "new", "native", [str(f.root)]

    def check(self, text):
        return audit.check(*self.args, text)

    def statuses(self, text):
        return [row["status"] for row in self.check(text)["rows"]]

    def test_176_detached_in_three_recreated_projects_and_118_intact_in_twenty(self):
        # Synthetic distribution from Codex #67678. Each missing project now
        # has an empty replacement, so it can be selected for an inventory.
        f = self.f
        projects, mapping, assignments, groups, free = {}, {}, {}, {}, []
        sizes = [120, 33, 23] + [6] * 18 + [5, 5]
        with fixtures.edit(f.s) as db:
            db.execute("DELETE FROM threads")
            for i, size in enumerate(sizes):
                key, sid, root = f"local{i}", f"server{i}", str(f.root / str(i))
                projects[key] = dict(id=key, name="Same name", rootPaths=[root])
                mapping[key] = sid
                groups[key] = [f"thread-{i}-{n}" for n in range(size)]
                db.execute("INSERT INTO projects VALUES(?,'Same name','{}')", (sid,))
                db.execute("INSERT INTO project_roots VALUES(?,?,0)", (sid, root))
                db.executemany("INSERT INTO threads VALUES(?,?,?,'cli',0,'owner',NULL,NULL)",
                               [(tid, None if i < 3 else sid, root) for tid in groups[key]])
                if i < 3:
                    free.extend(groups[key])
                else:
                    assignments.update({tid: dict(projectKind="local", projectId=key) for tid in groups[key]})
        f.change(ps.PROJECTS, projects)
        f.change(ps.MAPPING, {f.host: mapping})
        f.change(ps.PROJECTLESS, free)
        f.change(ps.ASSIGNMENTS, assignments)
        before = files(f.home)
        detached = verified = 0
        choices = audit.targets(f.home)
        self.assertEqual([item["target"] for item in choices], list(groups))
        for i, choice in enumerate(choices):
            key = choice["target"]
            result = audit.check(f.home, key, choice["server"], choice["roots"], "\n".join(groups[key]))
            self.assertEqual(result["extras"], 0)
            self.assertEqual(result["counts"]["detached" if i < 3 else "verified"], sizes[i])
            detached += result["counts"]["detached"]
            verified += result["counts"]["verified"]
        self.assertEqual((detached, verified), (176, 118))
        self.assertEqual(files(f.home), before)

    def test_only_user_ids_in_order_and_no_sidecars_created(self):
        f = self.f
        before = files(f.home)
        with patch.object(store, "connect", side_effect=AssertionError):
            self.assertEqual(audit.targets(f.home), [
                dict(name="Project", target="new", server="native", roots=[str(f.root)])])
            result = self.check("  two \r\n\n kept\n\t absent \n")
        self.assertEqual(files(f.home), before)
        self.assertEqual(result["rows"], [dict(id="two", status="detached"), dict(id="kept", status="verified"),
                                          dict(id="absent", status="missing")])
        self.assertEqual(set(result["counts"]), set(audit.STATUSES))
        self.assertEqual(sum(result["counts"].values()), 3)
        for private in ("private title", "control", "owner", "Project", str(f.root)):
            self.assertNotIn(private, str(result))

    def test_invalid_and_large_inventories(self):
        many = "\n".join(str(i) for i in range(10000))
        for text in ("", " \n", "one\n one ", "one two", "one,two", "x" * 129, "a\0", many + "\nmore"):
            self.assertRaises(store.RecoveryError, self.check, text)
        self.assertEqual(self.check(many)["counts"]["missing"], 10000)

    def test_both_stores_must_agree_and_extras_are_a_union(self):
        f = self.f
        f.change(ps.ASSIGNMENTS, {"one": f.new, "kept": f.new, "private-extra": f.new})
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET project_id='native' WHERE id='two'")
        f.change(ps.PROJECTLESS, ["kept"])
        self.assertEqual(self.statuses("one\ntwo\nkept\ncontrol"), ["conflict"] * 4)
        result = self.check("control")
        self.assertEqual(result["extras"], 4)
        self.assertNotIn("private-extra", str(result))

    def test_wrong_project_requires_another_valid_pair(self):
        f = self.f
        rival = dict(id="second", name="Project", rootPaths=[str(f.root)])
        f.change(ps.PROJECTS, dict(f.data[ps.PROJECTS], second=rival))
        f.change(ps.MAPPING, {f.host: {"new": "native", "second": "server2"}})
        f.change(ps.ASSIGNMENTS, {"kept": dict(f.new, projectId="second")})
        with fixtures.edit(f.s) as db:
            db.execute("INSERT INTO projects VALUES('server2','Project','{}')")
            db.execute("INSERT INTO project_roots VALUES('server2',?,0)", (str(f.root),))
            db.execute("UPDATE threads SET project_id='server2' WHERE id='kept'")
        self.assertEqual(self.statuses("kept"), ["wrong_project"])
        f.change(ps.MAPPING, f.data[ps.MAPPING])
        self.assertEqual(self.statuses("kept"), ["conflict"])

    def test_pending_child_remote_and_mixed_owner(self):
        f = self.f
        f.change(store.OWNER_MIGRATION + "owner", {f.host: {"pendingThreadAssignmentIds": ["kept"]}})
        f.change(store.WORKSPACE + "one", {"pendingCoreUpdate": True})
        f.change(ps.HOSTS, {"two": "remote"})
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET attached_thread_parent_id='one' WHERE id='control'")
        self.assertEqual(self.statuses("kept\none\ntwo\ncontrol"), ["blocked"] * 4)
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET creator_account_id='another' WHERE id='two'")
        self.assertRaises(store.RecoveryError, self.check, "kept")
        self.assertRaises(store.RecoveryError, audit.targets, f.home)

    def test_stale_roots_mapping_or_project_deletion(self):
        f = self.f
        self.assertRaises(store.RecoveryError, audit.check, f.home, "new", "stale", [str(f.root)], "kept")
        self.assertRaises(store.RecoveryError, audit.check, f.home, "new", "native", [str(f.base)], "kept")
        for key, value in [(ps.MAPPING, {f.host: {"new": "native", "alias": "native"}}),
                           (store.DELETIONS, {f.host: {"new": {"projectId": "native"}}})]:
            f.change(key, value)
            self.assertRaises(store.RecoveryError, self.check, "kept")
            self.assertRaises(store.RecoveryError, audit.targets, f.home)
            f.change(key, f.data.get(key, {}))

    def test_transcripts_are_checked_by_metadata_and_shared_paths_fail(self):
        f = self.f
        path = f.home / "archived_sessions" / "rollout-kept.jsonl"
        path.parent.mkdir()
        path.write_bytes(b"private body")
        with fixtures.edit(f.s) as db:
            db.execute("ALTER TABLE threads ADD COLUMN rollout_path TEXT")
            db.execute("UPDATE threads SET rollout_path=?, archived=1 WHERE id='kept'", (str(path),))
        with patch.object(Path, "open", side_effect=AssertionError):
            self.assertTrue(self.check("kept")["fileCheck"])
            self.assertEqual(self.statuses("kept\none"), ["verified", "unavailable"])
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET rollout_path=? WHERE id='two'", (str(path),))
        self.assertEqual(self.statuses("kept"), ["unavailable"])
        path.unlink()
        self.assertEqual(self.statuses("kept"), ["unavailable"])

    def test_wal_is_never_ignored_or_modified(self):
        f = self.f
        (f.home / (store.SERVER + "-wal")).write_bytes(b"incomplete")
        before = files(f.home)
        self.assertRaisesRegex(store.RecoveryError, "WAL", audit.targets, f.home)
        self.assertRaisesRegex(store.RecoveryError, "WAL", self.check, "kept")
        self.assertEqual(files(f.home), before)

    def test_linked_profile_is_refused(self):
        alias = self.f.base / "alias"
        try:
            alias.symlink_to(self.f.home, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        self.assertRaises(store.RecoveryError, audit.targets, alias)
        self.assertRaises(store.RecoveryError, audit.check, alias, *self.args[1:], "one")


if __name__ == "__main__":
    unittest.main()
