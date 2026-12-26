"""The desktop assistant must keep project creation explicit at every step."""
from pathlib import Path
from unittest.mock import patch
import unittest

import test_recovery_gui as fixtures


def proposal():
    item = fixtures.preview("fresh")
    item.update(rebuild=True, pending=39, kept=0)
    item["entries"][0]["state"] = "pending"
    return item


class RebuildUI(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.GuiTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.app = self.f.app
        self.plan = dict(entries=proposal()["entries"])
        fixtures.ui.filedialog.askopenfilename.return_value = "earlier.json.bak"

    def select(self, preview=None):
        f, a = self.f, self.app
        with patch.object(fixtures.ui, "Picker") as picker:
            picker.return_value.show.return_value = (self.plan, "fresh", "app-fresh")
            a.find_chats(rebuild=True)
            a.pool.submit.assert_called_with(f.backend.scan, Path("test-home"),
                                             Path("earlier.json.bak"), False, True)
            self.assertFalse(f.enabled(a.rebuild))
            _, callback, op, future = f.root.after.call_args.args
            future.set_result([proposal(), fixtures.preview("other")])
            callback(op, future)
            picker.assert_called_once_with(a.root, a.tr, [proposal()], False)
            a.pool.submit.assert_called_with(f.backend.preview, Path("test-home"), self.plan)
            f.finish([proposal() if preview is None else preview])

    def test_explicit_rebuild_separate_preview_and_consent(self):
        a, f = self.app, self.f
        self.assertTrue(f.enabled(a.rebuild))
        self.select()
        self.assertTrue(a.creating)
        self.assertFalse(f.enabled(a.primary))
        self.assertIn("fresh ID", f.text())
        self.assertIn("keeps the new project", f.text())
        self.assertIn("experimental", f.text())
        a.run("apply")
        self.assertFalse(a.busy)
        f.consent()
        a.switch_language()
        self.assertIn("不继承原云端关联", f.text())
        self.assertTrue(any("新建本地项目并恢复 39 条" == c.kwargs.get("text")
                            for c in fixtures.ui.ttk.Button.call_args_list))
        self.assertFalse(f.enabled(a.primary))
        f.consent()
        self.assertTrue(f.enabled(a.primary))
        a.run("apply")
        a.pool.submit.assert_called_with(f.backend.apply, Path("test-home"),
                                          self.plan, "fresh", "snapshot-fresh")
        f.finish(dict(fixtures.result("restored"), rebuild=True))
        self.assertIn("保留新建的本地项目", f.text())
        self.assertFalse(a.rebuild_review)
        self.assertFalse(f.enabled(a.undo))

    def test_rebuild_never_falls_back_to_ordinary_target(self):
        self.select(fixtures.preview("fresh"))
        self.assertIsNone(self.app.choice)
        self.assertFalse(self.f.enabled(self.app.primary))

    def test_imported_checklist_cannot_request_creation(self):
        self.select()
        self.f.load(proposal())
        self.assertFalse(self.app.rebuild_review)
        self.assertIsNone(self.app.choice)
        self.assertFalse(self.f.enabled(self.app.primary))
        self.app.find_chats(inventory=True, rebuild=True)
        self.assertFalse(self.app.busy)

    def test_picker_cancel_clears_superseded_approval(self):
        a, f = self.app, self.f
        f.load(fixtures.preview())
        f.consent()
        with patch.object(fixtures.ui, "Picker") as picker:
            picker.return_value.show.return_value = None
            a.find_chats(rebuild=True)
            f.finish([proposal()])
        self.assertFalse(f.enabled(a.primary))
        self.assertIsNone(a.choice)
        self.assertIsNone(a.selection)
        self.assertIsNone(a.paths["checklist"])

    def test_resume_and_undo_reminders(self):
        a, f = self.app, self.f
        a.switch_page(True)
        f.folder("folder", "test-batch")
        f.consent()
        a.run("verify")
        f.finish(dict(fixtures.result("partial", 0, "prepared"), rebuild=True))
        self.assertIn("new local project registration", f.text())
        self.assertFalse(f.enabled(a.resume))
        f.consent()
        a.run("resume")
        a.pool.submit.assert_called_with(f.backend.resume, Path("test-home"), Path("test-batch"), "prepared")
        f.finish(dict(fixtures.result("restored"), rebuild=True))
        f.consent()
        a.run("verify")
        f.finish(dict(fixtures.result("restored"), rebuild=True))
        f.consent()
        fixtures.ui.messagebox.askyesno.return_value = False
        a.run("undo")
        request = fixtures.ui.messagebox.askyesno.call_args
        self.assertEqual(request.kwargs["default"], "no")
        self.assertIn("new local project will remain", request.args[1])
        self.assertFalse(a.busy)


if __name__ == "__main__":
    unittest.main()
