"""Historical recovery review tests use disposable paired WAL profiles."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import project_snapshot as ps
import recovery as core
import recovery_store as store
import recovery_review as review
import test_recovery as fixtures


class Review(unittest.TestCase):
    def setUp(self):
        self.f = f = fixtures.Batch()
        self.addCleanup(f.doCleanups)
        f.setUp()
        self.old = f.base / "original.json.bak"
        self.project = dict(id="old", name="Original", rootPaths=[str(f.root)],
                            chatGptBacking={"id": "retired"})
        self.assign = dict(projectId="old", projectKind="local")
        self.desk = {ps.PROJECTS: {"old": self.project},
                     ps.ASSIGNMENTS: {k: self.assign for k in ("one", "missing", "kept")}}

    def scan(self, source=None, titles=False):
        self.old.write_text(json.dumps(source if source is not None else self.desk), encoding="utf-8")
        return review.scan(self.f.home, self.old, titles)

    def test_legacy_json_to_checked_subset_without_writes(self):
        f = self.f
        before = (f.s.read_bytes(), f.d.read_bytes())
        choice, = self.scan()
        self.assertEqual((choice["missing"], choice["blocked"], choice["kept"]), (1, 0, 1))
        self.assertEqual((choice["target"], choice["server"]), ("new", "native"))
        self.assertEqual([e["evidence"] for e in choice["entries"]], ["prior", "hint", "hint"])
        self.assertNotIn("private title", str(choice))
        choice, = self.scan(titles=True)
        self.assertEqual(choice["entries"][0]["title"], "private title")
        for ids in ([], ["missing"], ["one", "one"], ["one", "kept"]):
            self.assertRaises(core.RecoveryError, review.make_plan, choice, ids)
        plan = review.make_plan(choice, {"one", "two"})
        self.assertEqual(plan["entries"], f.payload["entries"][:2])
        self.assertNotIn("private title", str(plan))
        self.assertNotIn("retired", str(plan))
        self.assertEqual((f.s.read_bytes(), f.d.read_bytes()), before)
        self.assertFalse((f.home / store.VAULT).exists())
        f.payload = plan
        f.save()
        batch = f.apply()
        self.assertEqual(batch["verified"], 2)
        self.assertIsNone(f.ids()["control"])
        self.assertEqual(core.undo(f.home, batch["folder"])["status"], "reverted")
        self.assertEqual(f.settings(), f.data)

    def test_current_and_historical_conflicts(self):
        f = self.f
        self.desk[ps.HOSTS] = {"one": "remote"}
        self.desk[ps.ASSIGNMENTS]["control"] = dict(projectId="other", projectKind="local")
        self.desk[ps.PROJECTLESS] = ["two"]
        choice, = self.scan()
        self.assertEqual((choice["missing"], choice["blocked"], choice["kept"]), (1, 1, 1))
        self.assertFalse(choice["entries"])
        self.desk.pop(ps.HOSTS)
        f.change(store.OWNER_MIGRATION + "owner", {f.host: {"pendingThreadAssignmentIds": ["one"]}})
        self.assertEqual(self.scan()[0]["blocked"], 1)
        f.change(store.OWNER_MIGRATION + "owner", {})
        f.change(store.WORKSPACE + "one", {"pendingCoreUpdate": True})
        self.assertEqual(self.scan()[0]["blocked"], 1)
        f.change(store.WORKSPACE + "one", {})
        f.change(ps.HOSTS, {"one": "remote"})
        self.assertEqual(self.scan()[0]["blocked"], 1)

    def test_old_and_new_competing_paths_exclude_hints(self):
        f = self.f
        rival = dict(id="rival", name="Other", rootPaths=[str(f.base)])
        self.desk[ps.PROJECTS]["rival"] = rival
        self.assertEqual([x["id"] for x in self.scan()[0]["entries"]], ["one"])
        self.desk[ps.PROJECTS].pop("rival")
        f.change(ps.PROJECTS, dict(f.data[ps.PROJECTS], rival=rival))
        self.assertEqual([x["id"] for x in self.scan()[0]["entries"]], ["one"])

    def test_linked_deleting_mismatched_or_ambiguous_targets_fail(self):
        f = self.f
        for key, change in [
            (ps.PROJECTS, {"new": dict(f.data[ps.PROJECTS]["new"], retiredChatGptBacking={})}),
            (ps.PROJECTS, {"new": dict(f.data[ps.PROJECTS]["new"], hostId="elsewhere")}),
            (ps.PROJECTS, {"new": dict(f.data[ps.PROJECTS]["new"], rootPaths=[str(f.base)])}),
            (ps.MAPPING, {f.host: {"new": "native", "other": "native"}}),
            (store.DELETIONS, {f.host: {"new": {"projectId": "native"}}}),
        ]:
            with self.subTest(key=key):
                f.change(key, change)
                self.assertRaises(core.RecoveryError, self.scan)
                f.change(key, f.data.get(key, {}))

    def test_child_rows_excluded_and_mixed_accounts_refused(self):
        f = self.f
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET source='subagent' WHERE id='one'")
            db.execute("UPDATE threads SET attached_thread_parent_id='one' WHERE id='two'")
        choice, = self.scan()
        self.assertEqual(choice["blocked"], 1)
        self.assertEqual([e["id"] for e in choice["entries"]], ["control"])
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET creator_account_id='other' WHERE id='two'")
        self.assertRaises(core.RecoveryError, self.scan)

    def test_exported_sources_and_conflicting_old_assignments(self):
        f = self.f
        server = dict(projects=[dict(id="earlier", name="Old", rootPaths=[str(f.root)])],
                      threads=[dict(id="two", projectId="earlier", child=False, owner="1")])
        source = dict(format="ThreadDelta/projects-1", server=server, desktop=None)
        choice, = self.scan(source)
        self.assertEqual(choice["entries"][0]["id"], "two")
        self.assertEqual(choice["entries"][0]["evidence"], "prior")
        self.desk[ps.MAPPING] = {f.host: {"old": "earlier"}}
        source["desktop"] = ps.desktop_data(self.desk)
        choice, = self.scan(source)
        self.assertEqual([e["id"] for e in choice["entries"] if e["evidence"] == "prior"], ["one", "two"])
        server["threads"].append(dict(id="one", projectId="other", child=False, owner="1"))
        self.assertEqual(self.scan(source)[0]["blocked"], 1)
        server["threads"][1]["owner"] = "2"
        self.assertRaises(core.RecoveryError, self.scan, source)
        server["threads"].pop()
        source["desktop"][ps.MAPPING]["local:2"] = {"old": "another"}
        self.assertRaises(core.RecoveryError, self.scan, source)
        self.assertRaises(core.RecoveryError, self.scan, f.payload)
        self.assertRaises(core.RecoveryError, self.scan, dict(self.desk, demo=True))

    def test_only_committed_wal_data_is_shown(self):
        f = self.f
        subprocess.run([sys.executable, "-B", "-c", """
import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute("PRAGMA wal_autocheckpoint=0")
db.execute("UPDATE threads SET title='verified WAL' WHERE id='one'")
db.commit()
db.execute("UPDATE threads SET title='unfinished' WHERE id='one'")
os._exit(0)
""", str(f.s)], check=True)
        self.assertGreater(Path(str(f.s) + "-wal").stat().st_size, 0)
        self.assertEqual(self.scan(titles=True)[0]["entries"][0]["title"], "verified WAL")
        self.assertFalse((f.home / store.VAULT).exists())

    def test_inventory_is_explicit_and_revalidated(self):
        f = self.f
        choice, = review.scan(f.home)
        self.assertFalse(choice["entries"])
        for text in ("", "one with comment", "one\none"):
            self.assertRaises(core.RecoveryError, review.inventory, choice, text)
        f.payload = review.inventory(choice, " one\r\n\n two ")
        self.assertEqual(f.payload["entries"], [dict(id=i, evidence="inventory") for i in ("one", "two")])
        f.save()
        self.assertEqual(f.preview()["pending"], 2)
        f.change(ps.PROJECTLESS, ["one"])
        self.assertRaises(core.RecoveryError, f.preview)

    def test_current_folder_review_without_history_is_read_only(self):
        f = self.f
        before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in f.home.iterdir()}
        choice, = core.scan_folders(f.home)
        self.assertTrue(choice["folderReview"])
        self.assertFalse(choice["fileCheck"])
        self.assertFalse(choice.get("rebuild"))
        self.assertEqual(choice["original"]["id"], "current-folder-review")
        self.assertEqual({e["id"] for e in choice["entries"]}, {"one", "two", "control"})
        self.assertEqual({e["evidence"] for e in choice["entries"]}, {"hint"})
        self.assertFalse(any(e["title"] for e in choice["entries"]))
        titled, = core.scan_folders(f.home, True)
        self.assertEqual({e["title"] for e in titled["entries"]}, {"private title"})
        self.assertEqual(before, {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in f.home.iterdir()})
        for ids in ([], ["kept"], ["one", "one"]):
            self.assertRaises(core.RecoveryError, review.make_plan, choice, ids)
        plan = review.make_plan(titled, ["one", "two"])
        self.assertNotIn("private title", str(plan))
        preview, = core.preview(f.home, plan)
        self.assertEqual(preview["pending"], 2)
        restored = core.apply(f.home, plan, preview["target"], preview["token"])
        self.assertEqual(restored["verified"], 2)
        self.assertIsNone(f.ids()["control"])
        self.assertEqual(core.undo(f.home, restored["folder"])["status"], "reverted")
        self.assertEqual(f.settings(), f.data)

    def test_current_folder_review_excludes_disagreement_and_competitors(self):
        f = self.f
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET project_id='native' WHERE id='two'")
        f.change(ps.ASSIGNMENTS, dict(f.data[ps.ASSIGNMENTS], control=f.new))
        choice, = core.scan_folders(f.home)
        self.assertEqual([e["id"] for e in choice["entries"]], ["one"])
        plan = review.make_plan(choice, ["one"])
        p, = core.preview(f.home, plan)
        rival = dict(id="rival", name="Other", rootPaths=[str(f.base)])
        f.change(ps.PROJECTS, dict(f.data[ps.PROJECTS], rival=rival))
        self.assertFalse(core.scan_folders(f.home)[0]["entries"])
        self.assertRaises(core.RecoveryError, core.preview, f.home, plan)
        self.assertRaises(core.RecoveryError, core.apply, f.home, plan, p["target"], p["token"])
        self.assertIsNone(f.ids()["one"])
        self.assertFalse((f.home / store.VAULT).exists())

    def test_current_folder_review_excludes_remote_child_and_pending(self):
        f = self.f
        f.change(ps.HOSTS, {"one": "remote"})
        f.change(store.WORKSPACE + "two", {"pendingCoreUpdate": True})
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET source='subagent' WHERE id='control'")
        choice, = core.scan_folders(f.home)
        self.assertFalse(choice["entries"])
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET creator_account_id='different' WHERE id='control'")
        self.assertRaises(core.RecoveryError, core.scan_folders, f.home)

    def test_current_folder_review_requires_current_local_destination(self):
        f = self.f
        for value in ({}, {"new": dict(f.data[ps.PROJECTS]["new"], chatGptBacking={"id": "cloud"})}):
            f.change(ps.PROJECTS, value)
            self.assertRaises(core.RecoveryError, core.scan_folders, f.home)
        self.assertFalse((f.home / store.VAULT).exists())

    def test_current_folder_review_excludes_missing_marker_and_outside_folder(self):
        f = self.f
        f.change(ps.PROJECTLESS, ["one", "two", "absent"])
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET cwd=? WHERE id='two'", (str(f.base / "work-other"),))
        choice, = core.scan_folders(f.home)
        self.assertEqual([e["id"] for e in choice["entries"]], ["one"])
        self.assertFalse((f.home / store.VAULT).exists())

    def test_current_folder_review_refuses_pending_wal_without_changes(self):
        f = self.f
        subprocess.run([sys.executable, "-B", "-c", """
import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute('PRAGMA wal_autocheckpoint=0')
db.execute("UPDATE threads SET title='changed' WHERE id='one'")
db.commit()
os._exit(0)
""", str(f.s)], check=True)
        before = {p.name: p.read_bytes() for p in f.home.iterdir()}
        self.assertRaisesRegex(core.RecoveryError, "non-empty WAL", core.scan_folders, f.home)
        self.assertEqual(before, {p.name: p.read_bytes() for p in f.home.iterdir()})


if __name__ == "__main__":
    unittest.main()
