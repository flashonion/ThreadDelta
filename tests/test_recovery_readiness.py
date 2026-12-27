"""Check what an offline recheck lets the user do next, on disposable WAL profiles."""
from pathlib import Path
import unittest

import test_recovery as fixtures
import test_recovery_gui as gui
import recovery as core
import recovery_store as store


class Readiness(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.Batch()
        self.addCleanup(self.f.doCleanups)
        self.f.setUp()
        self.screen = gui.GuiTests()
        self.addCleanup(self.screen.doCleanups)
        self.screen.setUp()
        self.screen.app.switch_page(True)

    def state(self, folder):
        return self.f.ids(), self.f.settings(), (folder / core.RECEIPT).read_bytes()

    def check(self, folder, *, reason=None, verified=3, action="undo"):
        before = self.state(folder)
        result = core.verify(self.f.home, folder)
        self.assertEqual(self.state(folder), before)
        self.assertEqual((result["verified"], result["total"]), (verified, 3))
        if reason:
            self.assertEqual(result.get("blocked"), reason)
        else:
            self.assertNotIn("blocked", result)

        # Exercise the real verify callback and button state with simulated widgets.
        screen = self.screen
        app = screen.app
        screen.folder("folder", str(folder))
        screen.consent()
        app.run("verify")
        screen.finish(result)
        screen.consent()
        self.assertTrue(screen.enabled(app.primary))  # Rechecking stays available.
        if reason and action == "resume":
            consent = gui.ui.ttk.Checkbutton.call_args.kwargs["text"]
            self.assertIn("selected the correct batch", consent)
        for op in ("undo", "resume"):
            allowed = reason is None and op == action
            self.assertEqual(app.can_change(op), allowed)
            self.assertEqual(screen.enabled(getattr(app, op)), allowed)

    def test_undo_preserves_new_chats_and_old_memberships(self):
        f = self.f
        original = f.ids()
        folder = Path(f.apply()["folder"])
        with fixtures.edit(f.s) as db:
            db.execute("INSERT INTO threads VALUES('new-chat','native',?,'cli',0,'owner',NULL,'later')",
                       (str(f.root),))
        f.change(store.ASSIGN, {**f.settings()[store.ASSIGN], "new-chat": f.new})
        self.check(folder)
        self.assertEqual(core.undo(f.home, folder)["status"], "reverted")
        self.assertEqual(f.ids(), {**original, "new-chat": "native"})
        self.assertEqual(f.settings()[store.ASSIGN], {**f.data[store.ASSIGN], "new-chat": f.new})
        self.check(folder, verified=1, action=None)

    def test_missing_backup_keeps_membership_counts_but_prevents_undo(self):
        folder = Path(self.f.apply()["folder"])
        backup = folder / store.DESKTOP
        saved = backup.rename(folder / "moved")
        self.check(folder, reason="backup")
        self.assertIn("Undo unavailable", self.screen.text())
        self.screen.app.switch_language()
        self.assertIn("暂时无法撤销", self.screen.text())
        self.assertIn("备份", self.screen.text())
        self.screen.consent()
        self.assertFalse(self.screen.enabled(self.screen.app.undo))
        self.assertFalse(backup.exists())
        saved.rename(backup)
        self.check(folder)

    def test_modified_backup_prevents_undo_even_after_a_good_recheck(self):
        f = self.f
        folder = Path(f.apply()["folder"])
        self.check(folder)
        with (folder / store.SERVER).open("ab") as backup:
            backup.write(b"changed")
        before = self.state(folder)
        self.assertRaises(core.RecoveryError, core.undo, f.home, folder)
        self.assertEqual(self.state(folder), before)
        self.check(folder, reason="backup")

    def test_later_desktop_edit_preserves_count_and_blocks_undo(self):
        f = self.f
        folder = Path(f.apply()["folder"])
        self.check(folder)
        f.change(store.ASSIGN, dict(f.settings()[store.ASSIGN], one=dict(f.new, hostId="local")))
        before = self.state(folder)
        self.assertRaises(core.RecoveryError, core.undo, f.home, folder)
        self.assertEqual(self.state(folder), before)
        self.check(folder, reason="assignment")

    def test_interrupted_restore_with_one_changed_link_cannot_resume(self):
        f = self.f
        folder = f.interrupt(f.apply)
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET project_id=NULL WHERE id='one'")
        self.check(folder, reason="memberships", verified=2, action="resume")

    def test_split_commit_allows_resume_unless_backup_changed(self):
        f = self.f
        folder = f.interrupt(f.apply)
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET project_id=NULL WHERE id IN ('one','two')")
        self.check(folder, verified=1, action="resume")
        backup = folder / store.SERVER
        saved = backup.rename(folder / "moved")
        self.check(folder, reason="backup", verified=1, action="resume")
        saved.rename(backup)
        self.assertEqual(core.resume(f.home, folder, "prepared")["verified"], 3)
        self.check(folder)

    def test_interrupted_undo_can_resume_after_desktop_already_reverted(self):
        f = self.f
        original = f.ids()
        folder = Path(f.apply()["folder"])
        f.interrupt(lambda: core.undo(f.home, folder))
        # Simulate the server still having the pre-undo memberships after a crash.
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET project_id='native' WHERE id IN ('one','two')")
        self.check(folder, verified=1, action="resume")
        self.assertEqual(core.resume(f.home, folder, "undoing")["status"], "reverted")
        self.assertEqual(f.ids(), original)
        self.assertEqual(f.settings(), f.data)

    def test_interrupted_undo_stops_for_a_later_desktop_edit(self):
        f = self.f
        folder = Path(f.apply()["folder"])
        restored = f.settings()
        f.interrupt(lambda: core.undo(f.home, folder))
        # This time only the server committed the undo.
        f.change(store.ASSIGN, dict(restored[store.ASSIGN], one=dict(f.new, hostId="local")))
        f.change(store.FREE, restored[store.FREE])
        self.check(folder, reason="assignment", verified=1, action="resume")
        before = self.state(folder)
        self.assertRaises(core.RecoveryError, core.resume, f.home, folder, "undoing")
        self.assertEqual(self.state(folder), before)


if __name__ == "__main__":
    unittest.main()
