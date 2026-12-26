"""Check the optional readiness inspection without a personal Codex home."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import recovery
from recovery_check import describe
from recovery_demo import sample_profile
import recovery_store as store
import test_recovery_gui as fixtures


class Check(unittest.TestCase):
    def test_read_only_counts_and_no_identity_leaks(self):
        for missing in (True, False):
            with sample_profile(missing) as (home, _, _, ids, _):
                def files():
                    return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in home.iterdir()}
                before = files()
                report = recovery.check_profile(home)
                self.assertEqual(files(), before)
                self.assertEqual(report, dict(markers=41, candidates=41, targets=int(not missing),
                                              rebuild=True, fileCheck=False))
                note = describe(report, lambda zh, en: zh)
                self.assertNotIn(str(home), note)
                self.assertNotIn(ids[0], note)
                self.assertIn("初筛", note)
                self.assertIn("重建消失的项目", note)
                self.assertEqual("从旧记录找回" in note, not missing)

    def test_unsupported_store_missing_files_and_journal(self):
        with sample_profile() as (home, *_):
            server = home / store.SERVER
            wal = home / (store.SERVER + "-wal")
            wal.write_bytes(b"incomplete")
            self.assertRaisesRegex(recovery.RecoveryError, "WAL", recovery.check_profile, home)
            self.assertEqual(wal.read_bytes(), b"incomplete")
            wal.unlink()
            with closing(sqlite3.connect(home / store.DESKTOP)) as db:
                db.execute("PRAGMA user_version=2")
            self.assertRaisesRegex(recovery.RecoveryError, "version 1", recovery.check_profile, home)
            server.unlink()
            self.assertRaisesRegex(recovery.RecoveryError, "state_5", recovery.check_profile, home)
            (home / store.DESKTOP).unlink()
            self.assertRaisesRegex(recovery.RecoveryError, "Desktop profile", recovery.check_profile, home)

    def test_ineligible_records_and_unsupported_rebuild(self):
        with sample_profile(True) as (home, *_):
            with closing(sqlite3.connect(home / store.SERVER)) as db, db:
                db.execute("DROP TABLE project_idempotency_keys")
                db.execute("ALTER TABLE threads ADD COLUMN rollout_path TEXT")
            report = recovery.check_profile(home)
            self.assertEqual(report["candidates"], 0)
            self.assertFalse(report["rebuild"])
            self.assertTrue(report["fileCheck"])
            self.assertIn("No eligible chats", describe(report, lambda zh, en: en))

    def test_gui_inspection_only_reports_and_clears_consent(self):
        f = fixtures.GuiTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.load(fixtures.preview())
        f.consent()
        a = f.app
        a.submit("check_profile", a.paths["home"])
        f.finish(dict(markers=41, candidates=40, targets=1, fileCheck=True, rebuild=True))
        self.assertIn("40 chats", fixtures.ui.messagebox.showinfo.call_args.args[1])
        self.assertFalse(f.enabled(a.primary))
        self.assertFalse(a.history)
        a.submit("check_profile", a.paths["home"])
        f.finish(fixtures.Failure("Missing state_5.sqlite. Both databases must be together."))
        self.assertIn("state_5.sqlite", fixtures.ui.messagebox.showerror.call_args.args[1])
        self.assertFalse(f.enabled(a.primary))


if __name__ == "__main__":
    unittest.main()
