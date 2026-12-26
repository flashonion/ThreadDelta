"""Disposable WAL profile tests for the offline recovery assistant."""
from contextlib import closing, contextmanager
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import recovery as core
import recovery_store as store
import project_snapshot as ps


@contextmanager
def edit(path):
    with closing(sqlite3.connect(path)) as db:
        with db:
            yield db


class Rehearsal(unittest.TestCase):
    def test_disposable_39_chat_rehearsal(self):
        self.assertEqual(core.rehearsal(), dict(verified=39, controls=2, undone=39))


class Batch(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.home = self.base / ".test # 数据"
        self.home.mkdir()
        self.root = self.base / "work"
        self.root.mkdir()
        self.d = self.home / store.DESKTOP
        self.s = self.home / store.SERVER
        self.plan = self.base / "checklist.json"
        self.host = "local:" + str(self.home)
        self.new = dict(projectId="new", projectKind="local")
        self.free = ["one", "control", "two"]
        self.data = {
            ps.PROJECTS: {"new": dict(id="new", name="Project", rootPaths=[str(self.root)])},
            ps.ASSIGNMENTS: {"one": None, "kept": self.new, "other": {"projectKind": "local", "projectId": "Z"}},
            ps.HOSTS: {"one": "local", "two": "local"},
            ps.PROJECTLESS: self.free[:],
            ps.MAPPING: {self.host: {"new": "native"}},
            "unrelated": {"value": 42},
        }
        with edit(self.d) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA user_version=1")
            db.execute("CREATE TABLE settings(scope TEXT,key TEXT,value TEXT, PRIMARY KEY(scope,key)) WITHOUT ROWID")
            db.executemany("INSERT INTO settings VALUES('global',?,?)",
                           [(k, json.dumps(v)) for k, v in self.data.items()])
        with edit(self.s) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE projects(id TEXT PRIMARY KEY,name TEXT,metadata TEXT);
                CREATE TABLE project_roots(project_id TEXT, path TEXT, position INTEGER);
                CREATE TABLE threads(id TEXT PRIMARY KEY, project_id TEXT REFERENCES projects(id),
                                     cwd TEXT,source TEXT,archived INTEGER,creator_account_id TEXT,
                                     attached_thread_parent_id TEXT,title TEXT);
                INSERT INTO projects VALUES ('native','Project','{}');
            """)
            db.execute("INSERT INTO project_roots VALUES('native',?,0)", (str(self.root),))
            for i in ("one", "two", "control", "kept"):
                db.execute("INSERT INTO threads VALUES(?,?,?,'cli',0,'owner',NULL,'private title')",
                           (i, "native" if i == "kept" else None, str(self.root)))
        self.payload = dict(format="ThreadDelta/review-1", demo=False,
                            original=dict(id="old", name="Old", rootPaths=[str(self.root)]),
                            entries=[dict(id="one", evidence="prior"), dict(id="two", evidence="hint"),
                                     dict(id="kept", evidence="prior")])
        self.save()

    def save(self):
        self.plan.write_text(json.dumps(self.payload), encoding="utf-8")

    def change(self, key, value):
        with edit(self.d) as db:
            db.execute("INSERT OR REPLACE INTO settings VALUES('global',?,?)", (key, json.dumps(value)))

    def settings(self):
        with edit(self.d) as db:
            return {k: json.loads(v) for k, v in db.execute("SELECT key,value FROM settings")}

    def ids(self):
        with edit(self.s) as db:
            return dict(db.execute("SELECT id,project_id FROM threads"))

    def preview(self):
        return core.preview(self.home, self.plan)[0]

    def apply(self, choice=None):
        p = choice or self.preview()
        return core.apply(self.home, self.plan, p["target"], p["token"])

    def test_mixed_batch_restores_only_needed_and_undo_preserves_new_chats(self):
        initial = self.ids()
        p = self.preview()
        self.assertEqual((p["pending"], p["kept"]), (2, 1))
        self.assertFalse((self.home / store.VAULT).exists())
        self.assertNotIn("private title", json.dumps(p))
        result = self.apply(p)
        self.assertEqual(result["verified"], 3)
        folder = Path(result["folder"])
        self.assertNotIn("private title", (folder / core.RECEIPT).read_text())
        self.assertEqual(self.apply()["status"], "unchanged")
        self.assertEqual(len(list(folder.parent.iterdir())), 1)
        self.change(ps.PROJECTLESS, ["control", "recent"])
        self.change(ps.ASSIGNMENTS, dict(self.settings()[ps.ASSIGNMENTS], extra=self.new))
        self.change("unrelated", 48)
        self.assertEqual(core.undo(self.home, folder)["status"], "reverted")
        self.assertEqual(initial, self.ids())
        self.assertEqual(self.settings()[ps.ASSIGNMENTS], dict(self.data[ps.ASSIGNMENTS], extra=self.new))
        self.assertEqual(self.settings()["unrelated"], 48)
        self.assertCountEqual(self.settings()[ps.PROJECTLESS], self.free + ["recent"])
        self.assertRaises(core.RecoveryError, core.undo, self.home, folder)

    def test_original_free_order_null_and_absent_assignments(self):
        folder = self.apply()["folder"]
        core.undo(self.home, folder)
        self.assertEqual(self.settings(), self.data)
        with edit(self.d) as db:
            db.execute("DELETE FROM settings WHERE key=?", (ps.ASSIGNMENTS,))
        self.payload["entries"].pop()
        self.save()
        folder = self.apply()["folder"]
        core.undo(self.home, folder)
        self.assertNotIn(ps.ASSIGNMENTS, self.settings())

    def test_rejects_old_or_edited_plan_and_demo(self):
        p = self.preview()
        self.payload["entries"].pop()
        self.save()
        self.assertRaises(core.RecoveryError, self.apply, p)
        self.payload["demo"] = True
        self.save()
        self.assertRaises(core.RecoveryError, self.preview)
        self.payload["demo"] = False
        self.payload["entries"].append(self.payload["entries"][0])
        self.save()
        self.assertRaises(core.RecoveryError, self.preview)
        self.assertEqual(self.settings(), self.data)

    def test_live_changes_invalidate_preview(self):
        p = self.preview()
        with edit(self.s) as db:
            db.execute("UPDATE threads SET archived=1 WHERE id='two'")
        self.assertRaises(core.RecoveryError, self.apply, p)
        self.assertFalse((self.home / store.VAULT).exists())

    def test_ineligible_server_rows(self):
        for assignment in ["creator_account_id='guest'", "source='subagent'",
                           "attached_thread_parent_id='control'", "project_id='native'", "cwd='/wrong'"]:
            with self.subTest(patch=assignment), edit(self.s) as db:
                db.execute("UPDATE threads SET " + assignment + " WHERE id='two'")
                db.commit()
                self.assertRaises(core.RecoveryError, self.preview)
                db.execute("UPDATE threads SET creator_account_id='owner',source='cli',"
                           "attached_thread_parent_id=NULL, project_id=NULL,cwd=? WHERE id='two'",
                           (str(self.root),))
        with edit(self.s) as db:
            db.execute("DELETE FROM threads WHERE id='one'")
        self.assertRaises(core.RecoveryError, self.preview)

    def test_remote_linked_pending_and_wrong_host_blocks(self):
        for key, value in [
            (ps.HOSTS, {"one": "durable"}),
            (ps.ASSIGNMENTS, {"one": dict(self.new, hostId="remote")}),
            (ps.PROJECTS, {"new": dict(self.data[ps.PROJECTS]["new"], chatGptBacking={"id": "bad"})}),
            (ps.PROJECTLESS, ["two", "control"]),
            (ps.MAPPING, {"local:/ignored": {"new": "native"}}),
            (ps.MAPPING, {self.host: {"new": "native", "second": "native"}}),
            (store.MIGRATION, {self.host: {"pendingThreadAssignmentIds": ["one"]}}),
            (store.OWNER_MIGRATION + "owner", {self.host: {"pendingThreadAssignmentIds": ["two"]}}),
            (store.DELETIONS, {self.host: {"new": {"projectId": "native"}}}),
            (store.WORKSPACE + "two", {"pendingCoreUpdate": True}),
        ]:
            with self.subTest(key=key):
                self.change(key, value)
                self.assertRaises(core.RecoveryError, self.preview)
                if key in self.data:
                    self.change(key, self.data[key])
                else:
                    with edit(self.d) as db:
                        db.execute("DELETE FROM settings WHERE key=?", (key,))

    def test_preserves_readable_backup_with_committed_wal_frames(self):
        # Exit without close() so the WAL is real, with no open handles at apply.
        subprocess.run([sys.executable, "-B", "-c", """
import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute("PRAGMA wal_autocheckpoint=0")
db.execute("UPDATE threads SET title='last WAL frame' WHERE id='control'")
db.commit()
os._exit(0)
""", str(self.s)], check=True)
        self.assertGreater(Path(str(self.s) + "-wal").stat().st_size, 0)
        folder = Path(self.apply()["folder"])
        with ps.offline_db(folder / store.SERVER) as old:
            row = old.execute("SELECT title,project_id FROM threads WHERE id='control'").fetchone()
            self.assertEqual(tuple(row), ("last WAL frame", None))
            self.assertIsNone(old.execute("SELECT project_id FROM threads WHERE id='one'").fetchone()[0])

    def test_process_exit_between_writes_and_resume(self):
        initial = self.ids()
        run = subprocess.run([sys.executable, "-B", "-c", """
import os, sys, recovery
home, plan = sys.argv[1:]
p = recovery.preview(home, plan)[0]
def stop(db, *args):
    assert db.execute("SELECT project_id FROM threads WHERE id='one'").fetchone()[0] == 'native'
    os._exit(37)
recovery.store.update_desktop = stop
recovery.apply(home, plan, p['target'], p['token'])
""", str(self.home), str(self.plan)], cwd=ROOT)
        self.assertEqual(run.returncode, 37)
        folder, = (self.home / store.VAULT).iterdir()
        self.assertEqual(self.settings(), self.data)
        self.assertEqual(self.ids(), initial)
        self.assertEqual(core.verify(self.home, folder)["phase"], "prepared")
        with self.assertRaisesRegex(core.RecoveryError, "interrupted") as err:
            self.preview()
        self.assertEqual(err.exception.folder, str(folder))
        self.assertEqual(core.resume(self.home, folder, "prepared")["verified"], 3)
        self.assertEqual(core.undo(self.home, folder)["status"], "reverted")
        self.assertEqual(self.settings(), self.data)
        self.assertEqual(self.ids(), initial)

    def test_resume_rechecks_a_new_overlapping_project(self):
        with mock.patch.object(store, "update_desktop", side_effect=sqlite3.OperationalError()):
            with self.assertRaises(core.RecoveryError) as err:
                self.apply()
        projects = dict(self.data[ps.PROJECTS], overlap=dict(id="overlap", rootPaths=[str(self.base)]))
        self.change(ps.PROJECTS, projects)
        self.assertRaisesRegex(core.RecoveryError, "overlaps", core.resume,
                               self.home, err.exception.folder, "prepared")
        self.assertIsNone(self.ids()["one"])

    def test_disk_full_before_preparation(self):
        old = self.ids()
        with mock.patch.object(store, "copy_databases", side_effect=OSError("simulated")):
            self.assertRaises(core.RecoveryError, self.apply)
        self.assertEqual(self.ids(), old)
        self.assertEqual(self.settings(), self.data)

    def test_failed_write_rolls_back_and_resume_finishes(self):
        initial = self.ids()
        with mock.patch.object(store, "update_desktop", side_effect=sqlite3.OperationalError("synthetic")):
            with self.assertRaises(core.RecoveryError) as err:
                self.apply()
        folder = Path(err.exception.folder)
        self.assertEqual(self.settings(), self.data)
        self.assertEqual(self.ids(), initial)
        self.assertEqual(core.verify(self.home, folder)["phase"], "prepared")
        self.assertRaises(core.RecoveryError, core.resume, self.home, folder, "undoing")
        self.assertEqual(core.resume(self.home, folder, "prepared")["status"], "restored")
        self.assertRaises(core.RecoveryError, core.resume, self.home, folder, "prepared")

    def interrupt(self, operation):
        # Both files committed, but process stopped before the completion receipt.
        save = core._phase
        def stop(folder, receipt, phase):
            if phase in ("restored", "reverted"):
                raise OSError("interrupted")
            return save(folder, receipt, phase)
        with mock.patch.object(core, "_phase", side_effect=stop):
            with self.assertRaises(core.RecoveryError) as err:
                operation()
        return Path(err.exception.folder)

    def test_interrupted_after_commit_idempotent(self):
        folder = self.interrupt(self.apply)
        result = core.verify(self.home, folder)
        self.assertEqual((result["status"], result["phase"]), ("restored", "prepared"))
        self.assertEqual(core.resume(self.home, folder, "prepared")["verified"], 3)

    def test_simulated_split_wal_commit_in_both_directions(self):
        folder = self.interrupt(self.apply)
        with edit(self.s) as db:
            db.execute("UPDATE threads SET project_id=NULL WHERE id IN ('one','two')")
        self.assertEqual(core.verify(self.home, folder)["status"], "partial")
        self.assertEqual(core.resume(self.home, folder, "prepared")["verified"], 3)
        self.interrupt(lambda: core.undo(self.home, folder))
        with edit(self.s) as db:
            db.execute("UPDATE threads SET project_id='native' WHERE id IN ('one','two')")
        self.assertEqual(core.resume(self.home, folder, "undoing")["status"], "reverted")
        self.assertEqual(self.settings(), self.data)

    def test_altered_batch_refuses_resume_or_undo(self):
        folder = self.interrupt(self.apply)
        with edit(self.s) as db:
            db.execute("UPDATE threads SET project_id=NULL WHERE id='one'")
        self.assertRaises(core.RecoveryError, core.resume, self.home, folder, "prepared")
        self.assertRaises(core.RecoveryError, core.undo, self.home, folder)
        self.assertIsNone(self.ids()["one"])

    def test_undo_rejects_new_assignment(self):
        folder = self.apply()["folder"]
        self.change(ps.ASSIGNMENTS, dict(self.settings()[ps.ASSIGNMENTS], one={"projectId": "later"}))
        self.assertRaises(core.RecoveryError, core.undo, self.home, folder)
        self.assertEqual(self.settings()[ps.ASSIGNMENTS]["one"]["projectId"], "later")

    def test_undo_conflict_keeps_completed_phase(self):
        folder = self.apply()["folder"]
        value = dict(self.settings()[ps.ASSIGNMENTS], one=dict(self.new, hostId="local"))
        self.change(ps.ASSIGNMENTS, value)
        self.assertRaisesRegex(core.RecoveryError, "edited", core.undo, self.home, folder)
        self.assertEqual(core.verify(self.home, folder)["phase"], "restored")
        self.assertEqual(self.settings()[ps.ASSIGNMENTS], value)

    def test_undo_cannot_remove_a_newer_restoration_to_the_same_target(self):
        first = self.apply()["folder"]
        self.change(ps.ASSIGNMENTS, self.data[ps.ASSIGNMENTS])
        self.change(ps.PROJECTLESS, self.free)
        with edit(self.s) as db:
            db.execute("UPDATE threads SET project_id=NULL WHERE id IN ('one','two')")
        second = self.apply()["folder"]
        self.assertRaisesRegex(core.RecoveryError, "newer batch", core.undo, self.home, first)
        self.assertEqual(core.verify(self.home, second)["verified"], 3)
        self.assertEqual(core.undo(self.home, second)["status"], "reverted")

    def test_backup_or_receipt_modified(self):
        folder = Path(self.apply()["folder"])
        with (folder / store.SERVER).open("ab") as f:
            f.write(b"changed")
        self.assertRaises(core.RecoveryError, core.undo, self.home, folder)
        path = folder / core.RECEIPT
        path.write_text(path.read_text().replace("native", "swapped"))
        self.assertRaises(core.RecoveryError, core.verify, self.home, folder)

    def test_write_trigger_cannot_modify_unrelated_rows(self):
        with edit(self.s) as db:
            db.execute("CREATE TRIGGER altered AFTER UPDATE OF project_id ON threads BEGIN "
                       "UPDATE threads SET title='wrong' WHERE id='control'; END")
        self.assertRaises(core.RecoveryError, self.apply)
        self.assertIsNone(self.ids()["one"])

    def test_profile_export_never_overwrites(self):
        out = self.base / "seen.json"
        self.assertTrue(core.export_snapshot(self.home, out)["desktop"])
        self.assertNotIn("private title", out.read_text())
        self.assertRaises(core.RecoveryError, core.export_snapshot, self.home, out)

    def test_competing_writer_blocks_apply(self):
        p = self.preview()
        with edit(self.d) as db:
            db.execute("BEGIN IMMEDIATE")
            self.assertRaises(core.RecoveryError, self.apply, p)
        self.assertEqual(self.settings(), self.data)


if __name__ == "__main__":
    unittest.main()
