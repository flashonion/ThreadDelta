"""Exercise creation and interrupted paired registrations on private disposable databases."""
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import sys
import unittest
from unittest import mock
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import project_snapshot as ps
import recovery as core
import recovery_rebuild as rebuild
import recovery_review as review
import recovery_store as store
from recovery_demo import sample_profile
from test_recovery import edit


class Rebuild(unittest.TestCase):
    def setUp(self):
        tmp = sample_profile(missing=True)
        self.home, self.file, self.old, self.chosen, self.controls = tmp.__enter__()
        self.addCleanup(tmp.__exit__, None, None, None)
        self.desktop = self.home / store.DESKTOP
        self.server = self.home / store.SERVER
        self.host = 'local:' + str(self.home)
        self.root = self.home.parent / 'Atlas'
        self.choice, = core.scan(self.home, self.old, rebuild=True)
        self.plan = review.make_plan(self.choice, self.chosen)
        self.p, = core.preview(self.home, self.plan)
        self.before = ps.snapshot(self.home)

    def apply(self):
        return core.apply(self.home, self.plan, self.p["target"], self.p["token"])

    def setting(self, key, value):
        with edit(self.desktop) as db:
            db.execute("INSERT OR REPLACE INTO settings VALUES('global',?,?)", (key, json.dumps(value)))

    def interrupt(self):
        save = core._phase
        def stop(folder, receipt, phase):
            if phase == "restored":
                raise OSError()
            return save(folder, receipt, phase)
        with mock.patch.object(core, "_phase", side_effect=stop), self.assertRaises(core.RecoveryError) as err:
            self.apply()
        return Path(err.exception.folder)

    def split(self, name):
        # Simulate one WAL database committing before the other on power loss.
        batch = self.interrupt()
        with closing(sqlite3.connect((batch / name).as_uri() + '?mode=ro&immutable=1', uri=True)) as backup:
            with closing(sqlite3.connect(self.home / name)) as earlier:
                backup.backup(earlier)
        return batch

    def assert_restored(self, result):
        self.assertTrue(result["rebuild"])
        self.assertEqual((result["status"], result["verified"]), ("restored", 39))
        self.assertEqual(ps.snapshot(Path(result["folder"])), self.before)
        after = ps.snapshot(self.home)
        self.assertEqual(len(after["server"]["projects"]), 1)
        self.assertEqual(list(after["desktop"][ps.PROJECTS]), [self.p["target"]])
        self.assertEqual(after["desktop"][ps.PROJECTLESS], self.controls)
        self.assertEqual(set(after["desktop"][ps.ASSIGNMENTS]), set(self.chosen))
        with edit(self.desktop) as db:
            row = db.execute("SELECT value FROM settings WHERE key=?", (ps.PROJECTS,)).fetchone()
            project = json.loads(row[0])[self.p["target"]]
            self.assertEqual(set(project), {"id", "name", "createdAt", "updatedAt", "rootPaths"})
            self.assertEqual(json.loads(db.execute("SELECT value FROM settings WHERE key='project-order'").fetchone()[0]),
                             [self.p["target"]])
        with edit(self.server) as db:
            self.assertEqual(db.execute("SELECT metadata FROM projects").fetchall(), [("{}",)])
            self.assertEqual(db.execute("SELECT key,project_id FROM project_idempotency_keys").fetchall(),
                             [(self.p["target"], self.p["server"])])

    def test_new_registration_has_no_retired_link_or_reused_id(self):
        self.assertFalse((self.home / store.VAULT).exists())
        self.assertEqual(uuid.UUID(self.p["target"]).version, 4)
        self.assertEqual(uuid.UUID(self.p["server"]).version, 7)
        result = self.apply()
        self.assert_restored(result)
        self.assertRaises(core.RecoveryError, self.apply)
        self.assertRaises(core.RecoveryError, core.scan, self.home, self.old, rebuild=True)
        self.assertEqual(core.undo(self.home, result["folder"])["status"], "reverted")
        self.assertEqual(ps.snapshot(self.home)["server"]["threads"], self.before["server"]["threads"])
        existing, = core.scan(self.home, self.old)
        self.assertEqual(existing["target"], self.p["target"])
        self.assertEqual(len(existing["entries"]), 39)

    def test_no_creation_from_checklist_or_hints_alone(self):
        self.assertRaises(core.RecoveryError, core.scan, self.home, None, rebuild=True)
        self.assertRaises(core.RecoveryError, review.make_plan, self.choice, self.chosen[21:])
        injected = dict(self.plan, spec=self.choice["spec"], rebuild=True)
        self.file.write_text(json.dumps(injected))
        for value in (self.file, injected):
            self.assertRaises(core.RecoveryError, core.preview, self.home, value)
            self.assertRaises(core.RecoveryError, core.apply, self.home, value, self.p["target"], self.p["token"])
        self.assertEqual(ps.snapshot(self.home), self.before)

    def test_unknown_schema_stops_before_backup(self):
        with edit(self.server) as db:
            db.execute("ALTER TABLE projects ADD COLUMN unrecognized TEXT")
        self.assertRaises(core.RecoveryError, self.apply)
        self.assertFalse((self.home / store.VAULT).exists())

    def test_directory_missing_or_replaced(self):
        self.root.rename(self.home.parent / "moved")
        self.assertRaises(core.RecoveryError, self.apply)
        self.root.mkdir()
        self.assertRaises(core.RecoveryError, self.apply)
        self.assertFalse((self.home / store.VAULT).exists())

    def test_project_appearing_after_preview(self):
        self.setting(ps.PROJECTS, {"new": dict(id="new", name="Work", rootPaths=[str(self.root)])})
        self.assertRaises(core.RecoveryError, self.apply)
        self.setting(ps.PROJECTS, {})
        with edit(self.server) as db:
            db.execute("INSERT INTO projects VALUES('other','Other','{}',0,1,1)")
            db.execute("INSERT INTO project_roots VALUES('other',0,?)", (str(self.root),))
        self.assertRaises(core.RecoveryError, self.apply)
        self.assertFalse((self.home / store.VAULT).exists())

    def test_queued_change_between_preview_and_apply(self):
        self.setting(store.MIGRATION, {self.host: {"pendingThreadAssignmentIds": self.chosen[0:1]}})
        self.assertRaisesRegex(core.RecoveryError, "migration", self.apply)
        self.assertFalse((self.home / store.VAULT).exists())

    def test_old_pending_deletion(self):
        self.setting(store.DELETIONS, {self.host: {"old": {"projectId": "defunct"}}})
        self.assertRaisesRegex(core.RecoveryError, "deletion", self.apply)

    def test_changed_target_and_stale_preview(self):
        self.assertRaises(core.RecoveryError, core.apply, self.home, self.plan, "old", self.p["token"])
        other, = core.scan(self.home, self.old, rebuild=True)
        self.assertRaises(core.RecoveryError, core.apply, self.home, review.make_plan(other, self.chosen),
                          other["target"], self.p["token"])
        self.assertEqual(ps.snapshot(self.home), self.before)

    def test_no_write_on_partial_insert_error_and_safe_resume(self):
        with mock.patch.object(store, "update_server", side_effect=sqlite3.OperationalError()):
            with self.assertRaises(core.RecoveryError) as err:
                self.apply()
        self.assertEqual(ps.snapshot(self.home), self.before)
        self.assert_restored(core.resume(self.home, err.exception.folder, "prepared"))

    def test_interruption_after_both_commits(self):
        batch = self.interrupt()
        self.assertEqual(core.verify(self.home, batch)["status"], "restored")
        self.assert_restored(core.resume(self.home, batch, "prepared"))

    def test_only_desktop_committed(self):
        batch = self.split(store.SERVER)
        self.assertEqual(core.verify(self.home, batch)["status"], "partial")
        self.assert_restored(core.resume(self.home, batch, "prepared"))

    def test_only_server_committed(self):
        batch = self.split(store.DESKTOP)
        self.assertEqual(core.verify(self.home, batch)["status"], "partial")
        self.assert_restored(core.resume(self.home, batch, "prepared"))

    def test_late_migration_blocks_split_resume(self):
        batch = self.split(store.DESKTOP)
        self.setting(store.MIGRATION, {self.host: {"pendingThreadAssignmentIds": self.chosen[1:2]}})
        self.assertRaisesRegex(core.RecoveryError, "migration", core.resume, self.home, batch, "prepared")
        self.assertEqual(ps.snapshot(self.home)["desktop"][ps.PROJECTS], {})

    def test_inconsistent_pending_project_blocks_resume(self):
        batch = self.split(store.DESKTOP)
        with edit(self.server) as db:
            db.execute("UPDATE projects SET name='A user edit'")
        self.assertRaises(core.RecoveryError, core.resume, self.home, batch, "prepared")
        self.assertEqual(ps.snapshot(self.home)["desktop"][ps.PROJECTS], {})

    def test_moved_project_with_surviving_server_key_is_protected(self):
        with edit(self.server) as db:
            db.execute("INSERT INTO projects VALUES('live','Moved','{}',0,1,1)")
            db.execute("INSERT INTO project_roots VALUES('live',0,?)", (str(self.home.parent),))
            db.execute("INSERT INTO project_idempotency_keys VALUES('old','live',1)")
        self.assertRaisesRegex(core.RecoveryError, "still exists", core.scan, self.home, self.old, rebuild=True)

    def test_orphaned_original_key_is_preserved(self):
        with edit(self.server) as db:
            db.execute("INSERT INTO project_idempotency_keys VALUES('old','gone',1)")
        self.setting(ps.HOSTS, {self.chosen[1]: "local", self.controls[0]: "local"})
        result = self.apply()
        self.assertEqual(result["verified"], 39)
        core.undo(self.home, result["folder"])
        self.assertEqual(ps.snapshot(self.home)["desktop"][ps.HOSTS],
                         {self.chosen[1]: "local", self.controls[0]: "local"})
        with edit(self.server) as db:
            self.assertEqual(db.execute("SELECT project_id FROM project_idempotency_keys WHERE key='old'").fetchone(),
                             ("gone",))

    def test_registration_without_members_is_not_a_split_commit(self):
        batch = self.interrupt()
        with edit(self.server) as db:
            db.execute("UPDATE threads SET project_id=NULL")
        self.assertRaisesRegex(core.RecoveryError, "no longer agree", core.resume, self.home, batch, "prepared")

    def test_trigger_can_never_edit_other_data(self):
        with edit(self.server) as db:
            db.execute("CREATE TRIGGER changed AFTER INSERT ON projects BEGIN UPDATE threads SET archived=1; END")
        self.assertRaises(core.RecoveryError, self.apply)
        self.assertEqual(ps.snapshot(self.home), self.before)


if __name__ == "__main__":
    unittest.main()
