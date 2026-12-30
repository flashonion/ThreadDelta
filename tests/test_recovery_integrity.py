"""Adversarial fixtures and real-file preflight checks on disposable profiles."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import recovery as core
import recovery_store as store
import project_snapshot as ps
import test_recovery as fixtures


class Integrity(unittest.TestCase):
    def setUp(self):
        self.f = f = fixtures.Batch()
        self.addCleanup(f.doCleanups)
        f.setUp()

    def files(self):
        f = self.f
        paths = {}
        with fixtures.edit(f.s) as db:
            db.execute("ALTER TABLE threads ADD COLUMN rollout_path TEXT")
            for name, in db.execute("SELECT id FROM threads").fetchall():
                folder = "archived_sessions" if name == "two" else "sessions/2026/01/06"
                path = f.home / folder / ("rollout-example-" + name + ".jsonl")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'synthetic example\n')
                db.execute("UPDATE threads SET rollout_path=?, archived=? WHERE id=?",
                           (str(path), int(name == "two"), name))
                paths[name] = path
        return paths

    def share_path(self, paths):
        with fixtures.edit(self.f.s) as db:
            db.execute("UPDATE threads SET rollout_path=? WHERE id='control'", (str(paths["one"]),))

    def test_review_and_import_reject_a_path_claimed_by_an_unselected_thread(self):
        f, paths = self.f, self.files()
        self.share_path(paths)
        previous = f.base / "previous.json"
        previous.write_text(json.dumps({
            ps.PROJECTS: {"old": f.payload["original"]},
            ps.ASSIGNMENTS: {k: dict(projectId="old", projectKind="local") for k in ("one", "two")},
        }))
        choice, = core.scan(f.home, previous)
        self.assertEqual(choice["blocked"], 1)
        self.assertEqual([e["id"] for e in choice["entries"]], ["two"])
        with self.assertRaisesRegex(core.RecoveryError, "same transcript") as err:
            f.preview()
        self.assertNotIn(str(f.home), str(err.exception))
        self.assertFalse((f.home / store.VAULT).exists())

    def test_folder_review_excludes_shared_and_missing_transcripts(self):
        f, paths = self.f, self.files()
        self.share_path(paths)
        choice, = core.scan_folders(f.home)
        self.assertTrue(choice["fileCheck"])
        self.assertEqual([(e["id"], e["archived"]) for e in choice["entries"]], [("two", True)])
        paths["two"].unlink()
        self.assertFalse(core.scan_folders(f.home)[0]["entries"])
        self.assertFalse((f.home / store.VAULT).exists())

    def test_competing_path_aliases_do_not_hide_a_claim(self):
        f, paths = self.f, self.files()
        p = paths["one"]
        aliases = [str(p.parent / ".." / p.parent.name / p.name)]
        if os.name == "nt":
            aliases.append(str(p).swapcase())
        else:
            aliases.append("/" + str(p))
        for other in aliases:
            with self.subTest(other=other):
                with fixtures.edit(f.s) as db:
                    db.execute("UPDATE threads SET rollout_path=? WHERE id='control'", (other,))
                self.assertRaisesRegex(core.RecoveryError, "same transcript", f.preview)
        self.assertFalse((f.home / store.VAULT).exists())

    def test_claim_added_after_preview_blocks_apply_before_backup(self):
        f, paths = self.f, self.files()
        preview = f.preview()
        self.share_path(paths)
        before = f.ids(), f.settings()
        self.assertRaisesRegex(core.RecoveryError, "same transcript", f.apply, preview)
        self.assertEqual((f.ids(), f.settings()), before)
        self.assertFalse((f.home / store.VAULT).exists())

    def test_recheck_and_undo_refuse_a_new_competing_claim(self):
        f, paths = self.f, self.files()
        folder = Path(f.apply()["folder"])
        self.share_path(paths)
        before = f.ids(), f.settings(), (folder / core.RECEIPT).read_bytes()
        for operation in (core.verify, core.undo):
            self.assertRaisesRegex(core.RecoveryError, "same transcript", operation, f.home, folder)
            self.assertEqual((f.ids(), f.settings(), (folder / core.RECEIPT).read_bytes()), before)
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET rollout_path=? WHERE id='control'", (str(paths["control"]),))
        self.assertEqual(core.undo(f.home, folder)["status"], "reverted")
        self.assertTrue(all(p.read_bytes() == b"synthetic example\n" for p in paths.values()))

    def test_unrelated_duplicate_is_not_a_batch_conflict(self):
        f, paths = self.f, self.files()
        with fixtures.edit(f.s) as db:
            db.execute("INSERT INTO threads SELECT 'other',project_id,cwd,source,archived,"
                       "creator_account_id,attached_thread_parent_id,title,rollout_path "
                       "FROM threads WHERE id='control'")
        folder = Path(f.apply()["folder"])
        self.assertEqual(core.verify(f.home, folder)["verified"], 3)
        self.assertEqual(core.undo(f.home, folder)["status"], "reverted")

    def test_missing_empty_and_hard_link_block_apply_without_backup(self):
        f = self.f
        paths = self.files()
        preview = f.preview()
        paths["one"].unlink()
        for state in ("missing", "empty", "hardlink"):
            with self.subTest(state=state):
                if state == "empty":
                    paths["one"].touch()
                if state == "hardlink":
                    paths["one"].unlink()
                    os.link(paths["control"], paths["one"])
                with self.assertRaisesRegex(core.RecoveryError, "transcript") as err:
                    f.apply(preview)
                self.assertNotIn(str(f.home), str(err.exception))
                self.assertFalse((f.home / store.VAULT).exists())
                self.assertIsNone(f.ids()["one"])
                self.assertEqual(f.settings(), f.data)

    def test_foreign_paths_and_wrong_id_stop_before_file_probe(self):
        f = self.f
        outside = (f.base / "sessions" / "one.jsonl", f.home / "logs" / "one.jsonl",
                   f.home / "sessions" / ".." / "one.jsonl", f.home / "sessions" / "two.jsonl",
                   Path("sessions/one.jsonl"), Path("//server/share/sessions/one.jsonl"))
        with mock.patch.object(Path, "lstat", side_effect=AssertionError):
            for path in outside:
                with self.subTest(path=path):
                    self.assertRaises(core.RecoveryError, store.rollout_identity, f.home, "one", str(path))

    def test_inspect_only_metadata_and_reject_linked_ancestor(self):
        f = self.f
        paths = self.files()
        path = paths["one"]
        with mock.patch.object(Path, "open", side_effect=AssertionError):
            store.rollout_identity(f.home, "one", str(path))
        alias = f.home / "sessions" / "alias"
        try:
            alias.symlink_to(path.parent, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        self.assertRaises(core.RecoveryError, store.rollout_identity, f.home, "one", str(alias / path.name))

    def test_historical_scan_excludes_missing_files_before_review(self):
        f = self.f
        paths = self.files()
        paths["one"].unlink()
        paths["control"].unlink()
        previous = f.base / "previous.json"
        previous.write_text(json.dumps({
            ps.PROJECTS: {"old": f.payload["original"]},
            ps.ASSIGNMENTS: {k: dict(projectId="old", projectKind="local") for k in ("one", "two")},
        }))
        choice, = core.scan(f.home, previous)
        self.assertEqual(choice["blocked"], 1)
        self.assertEqual([e["id"] for e in choice["entries"]], ["two"])
        self.assertTrue(choice["entries"][0]["archived"])
        self.assertRaisesRegex(core.RecoveryError, "transcript", f.preview)

    def test_changed_rollout_location_expires_preview_and_restart_rechecks_files(self):
        f = self.f
        paths = self.files()
        preview = f.preview()
        changed = paths["one"].with_name("rollout-new-one.jsonl")
        paths["one"].rename(changed)
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET rollout_path=? WHERE id='one'", (str(changed),))
        self.assertRaisesRegex(core.RecoveryError, "Preview expired", f.apply, preview)
        self.assertFalse((f.home / store.VAULT).exists())
        folder = Path(f.apply()["folder"])
        self.assertNotIn(changed.name, (folder / core.RECEIPT).read_text())
        original = changed.read_bytes()
        changed.unlink()
        self.assertRaisesRegex(core.RecoveryError, "transcript", core.verify, f.home, folder)
        changed.write_bytes(original + b'new turn\n')
        self.assertEqual(core.verify(f.home, folder)["status"], "restored")
        core.undo(f.home, folder)
        self.assertEqual(changed.read_bytes(), original + b'new turn\n')

    def test_resume_rechecks_changed_transcript(self):
        f = self.f
        paths = self.files()
        with mock.patch.object(store, "update_server", side_effect=sqlite3.OperationalError()):
            with self.assertRaises(core.RecoveryError) as err:
                f.apply()
        path = paths["one"]
        held = path.with_suffix(".saved")
        path.rename(held)
        path.write_bytes(b'other bytes\n')
        folder = Path(err.exception.folder)
        self.assertRaisesRegex(core.RecoveryError, "Transcript files changed", core.resume,
                               f.home, folder, "prepared")
        self.assertIsNone(f.ids()["one"])
        held.replace(path)
        self.assertEqual(core.resume(f.home, folder, "prepared")["status"], "restored")

    def test_old_receipts_still_verify_and_undo(self):
        f = self.f
        self.files()
        folder = Path(f.apply()["folder"])
        receipt = json.loads((folder / core.RECEIPT).read_text())["payload"]
        receipt.pop("rollouts")
        core._phase(folder, receipt, receipt["phase"])
        self.assertEqual(core.verify(f.home, folder)["verified"], 3)
        self.assertEqual(core.undo(f.home, folder)["status"], "reverted")

    def test_unsupported_archive_marker_stops_imported_list(self):
        f = self.f
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET archived=2 WHERE id='one'")
        self.assertRaisesRegex(core.RecoveryError, "archive state", f.preview)

    def test_server_and_desktop_target_must_both_be_active_local_projects(self):
        f = self.f
        original = f.data[ps.PROJECTS]["new"]
        preview = f.preview()
        for meta in ({"hostId": "other"}, {"inactive": True}, {"retired": True}, {"linked": True}):
            with self.subTest(meta=meta):
                with fixtures.edit(f.s) as db:
                    db.execute("UPDATE projects SET metadata=?", (json.dumps(meta),))
                self.assertRaises(core.RecoveryError, f.apply, preview)
                with fixtures.edit(f.s) as db:
                    db.execute("UPDATE projects SET metadata='{}'")
                f.change(ps.PROJECTS, {"new": dict(original, **meta)})
                self.assertRaises(core.RecoveryError, f.apply, preview)
                f.change(ps.PROJECTS, {"new": original})
        self.assertFalse((f.home / store.VAULT).exists())

    def test_remote_server_snapshot_cannot_supply_prior_evidence(self):
        f = self.f
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE projects SET metadata=?", (json.dumps({"hostId": "remote-server"}),))
        snapshot = ps.snapshot(f.home)
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE projects SET metadata='{}'")
        self.assertEqual(snapshot["server"]["projects"][0]["hostId"], "other")
        prior = f.base / "earlier.json"
        for desktop in (snapshot["desktop"], None):
            prior.write_text(json.dumps(dict(snapshot, desktop=desktop)))
            self.assertRaisesRegex(core.RecoveryError, "No original projects", core.scan, f.home, prior)

    def test_schema_replace_conflict_cannot_delete_an_unselected_chat(self):
        f = self.f
        with fixtures.edit(f.s) as db:
            db.executescript("""
                ALTER TABLE threads RENAME TO old_threads;
                CREATE TABLE threads(id TEXT PRIMARY KEY,
                    project_id TEXT UNIQUE ON CONFLICT REPLACE REFERENCES projects(id),
                    cwd TEXT, source TEXT, archived INTEGER, creator_account_id TEXT,
                    attached_thread_parent_id TEXT, title TEXT);
                INSERT INTO threads SELECT * FROM old_threads;
                DROP TABLE old_threads;
            """)
        f.payload["entries"] = f.payload["entries"][:1]
        f.save()
        before = f.ids()
        self.assertRaises(core.RecoveryError, f.apply)
        self.assertEqual(f.ids(), before)
        self.assertEqual(f.settings(), f.data)

    def test_no_writer_between_verification_and_final_receipt(self):
        f = self.f
        saved = core._phase
        tested = []

        def check(folder, receipt, phase):
            if phase in ("restored", "reverted"):
                for path in (f.s, f.d):
                    with closing(sqlite3.connect(path, timeout=0)) as other:
                        with self.assertRaises(sqlite3.OperationalError):
                            other.execute("BEGIN IMMEDIATE")
                    tested.append(phase)
            return saved(folder, receipt, phase)

        with mock.patch.object(core, "_phase", side_effect=check):
            result = f.apply()
            core.undo(f.home, result["folder"])
        self.assertEqual(tested, ["restored", "restored", "reverted", "reverted"])


if __name__ == "__main__":
    unittest.main()
