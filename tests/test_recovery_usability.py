"""Exercise cancellation, search, small screens and keyboard review in isolation."""
import unittest
from pathlib import Path
from unittest.mock import Mock

import test_recovery_gui as fixtures
import recovery
from recovery_demo import sample_profile
from recovery_picker import Picker, fit_screen


class RestoreWorkflow(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.GuiTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.app = self.f.app

    def test_changing_profile_discards_imported_list(self):
        a, f = self.app, self.f
        f.load(fixtures.preview())
        f.consent()
        f.folder("home", "different-home")
        self.assertIsNone(a.paths["checklist"])
        self.assertFalse(a.busy)
        self.assertFalse(f.enabled(a.primary))
        self.assertFalse(f.enabled(a.preview))
        self.assertEqual(a.pool.submit.call_count, 1)

    def test_cancel_and_language_change_require_new_confirmation(self):
        a, f = self.app, self.f
        f.load(fixtures.preview())
        fixtures.ui.filedialog.askopenfilename.return_value = ""
        for action in (a.find_chats, lambda: a.pick("checklist"), a.switch_language):
            f.consent()
            action()
            self.assertFalse(a.ack.get())
            self.assertFalse(f.enabled(a.primary))
            a.run("apply")
            self.assertFalse(a.busy)

    def test_empty_and_ambiguous_state_instructions(self):
        f = self.f
        f.load(fixtures.preview(n=1))
        self.assertIn("No restore is needed", f.text())
        f.load(fixtures.preview("one"), fixtures.preview("two"))
        self.assertIn("Select a destination", f.text())
        self.assertFalse(f.enabled(self.app.primary))

    def test_latest_failure_clears_previous_batch(self):
        a, f = self.app, self.f
        a.chinese = True
        a.switch_page(True)
        self.assertIn("查找最近批次", f.text())
        f.folder("folder", "old-batch")
        a.submit("latest_batch", a.paths["home"])
        f.finish(fixtures.Failure("No recovery batch found in this profile."))
        self.assertIn("没有可复核的批次", f.text())
        self.assertIsNone(a.paths["folder"])
        f.consent()
        self.assertFalse(f.enabled(a.primary))
        self.assertFalse(f.enabled(a.resume))

    def test_navigation_invalidates_previous_check(self):
        a, f = self.app, self.f
        a.switch_page(True)
        f.folder("folder", "old-batch")
        f.consent()
        a.run("verify")
        f.finish(fixtures.result("restored"))
        self.assertTrue(a.checked)
        a.switch_page(False)
        a.switch_page(True)
        f.consent()
        self.assertFalse(f.enabled(a.undo))

    def test_default_size_respects_small_high_dpi_screen(self):
        window = Mock()
        window.winfo_fpixels.return_value = 192
        window.winfo_screenheight.return_value = 600
        window.winfo_screenwidth.return_value = 800
        fit_screen(window, 900, 686)
        window.geometry.assert_called_once_with("760x500")
        window.minsize.assert_called_once_with(620, 440)


class FolderPickerWorkflow(unittest.TestCase):
    def test_archive_filter_keeps_hidden_selection_and_never_bulk_selects_hints(self):
        # Use the actual filter, row, selection and preview logic even where
        # Tk has no display server. Native widget coverage is below.
        p = Picker.__new__(Picker)
        p.tr = lambda zh, en: en
        p.folder_review = True
        p.inventory = False
        p.projects = Mock()
        p.projects.current.return_value = 0
        folder = str(Path.cwd())
        rows = [dict(id="active", evidence="hint", title="", cwd=folder, archived=False),
                dict(id="archived", evidence="hint", title="", cwd=folder, archived=True)]
        p.choices = [dict(original=dict(id="current-folder-review", name="Atlas", rootPaths=[folder]),
                          target="target", server="server", entries=rows)]
        p.entries = {e["id"]: e for e in rows}
        p.selected = set()
        p.query = Mock()
        p.query.get.return_value = ""
        p.active_only = Mock()
        p.active_only.get.return_value = False
        p.tree = Mock()
        p.tree.get_children.return_value = []
        p.tree.focus.return_value = ""
        p.tree.exists.return_value = True
        p.detail, p.count, p.preview, p.priors = (Mock() for _ in range(4))
        p.filter()
        self.assertEqual(p.visible, ["active", "archived"])
        self.assertFalse(p.selected)
        p.priors.configure.assert_called_with(text="Select all previous", state="disabled")
        p.previous()
        self.assertFalse(p.selected)
        p.toggle("archived")
        p.active_only.get.return_value = True
        p.filter()
        self.assertEqual(p.visible, ["active"])
        self.assertEqual(p.selected, {"archived"})
        p.count.configure.assert_called_with(text="1 selected · 1 hidden")
        p.clear()
        p.toggle("active")
        p.window = Mock()
        # The final plan keeps the evidence as a hint and contains no title.
        p.finish()
        self.assertEqual(p.result[0]["entries"], [dict(id="active", evidence="hint")])
        self.assertEqual(p.result[1:], ("target", "server"))


class NativeReview(unittest.TestCase):
    def setUp(self):
        try:
            self.root = root = fixtures.ui.tk.Tk()
        except fixtures.ui.tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        self.errors = []
        root.report_callback_exception = lambda *args: self.errors.append(args)
        root.tk.call("tk", "scaling", 2.0)
        self.app = fixtures.ui.Assistant(root, recovery)
        self.addCleanup(self.app.pool.shutdown)
        root.update()
        self.app.chinese = False

    def test_filtered_bulk_review_and_keyboard(self):
        with sample_profile() as (home, _, old, chosen, _):
            picker = Picker(self.root, self.app.tr, recovery.scan(home, old))
            self.root.update()
            picker.query.set(chosen[0])
            picker.priors.invoke()
            self.assertEqual(picker.selected, {chosen[0]})
            picker.query.set(chosen[-1])
            self.assertIn("1 hidden", str(picker.count.cget("text")))
            self.assertTrue(picker.priors.instate(["disabled"]))
            picker.first_result(None)
            self.assertEqual(picker.tree.focus(), chosen[-1])
            picker.toggle(picker.tree.focus())
            self.assertEqual(picker.selected, {chosen[0], chosen[-1]})
            picker.query.set("nothing matches this")
            self.assertIn("No matches", picker.detail.get("1.0", "end"))
            picker.query.set("")
            picker.preview.invoke()
            self.assertEqual({e["id"] for e in picker.result[0]["entries"]}, {chosen[0], chosen[-1]})
            self.assertFalse(self.errors)

    def test_folder_review_never_preselects_or_bulk_selects_unverified_clues(self):
        with sample_profile() as (home, _, _, chosen, _):
            picker = Picker(self.root, self.app.tr, recovery.scan_folders(home))
            self.root.update()
            self.assertIn("39 folder clues", str(picker.info.cget("text")))
            self.assertFalse(picker.selected)
            self.assertTrue(picker.priors.instate(["disabled"]))
            picker.previous()
            self.assertFalse(picker.selected)
            self.assertTrue(picker.preview.instate(["disabled"]))
            picker.query.set(chosen[0])
            picker.first_result(None)
            picker.toggle(picker.tree.focus())
            picker.preview.invoke()
            self.assertEqual(picker.result[0]["entries"], [dict(id=chosen[0], evidence="hint")])
            self.assertFalse(self.errors)

    def test_small_window_can_scroll_to_full_form(self):
        self.root.geometry("620x440")
        self.root.update()
        canvas, = [w for w in self.app.frame.winfo_children() if isinstance(w, fixtures.ui.tk.Canvas)]
        body, = canvas.winfo_children()
        self.assertGreaterEqual(body.winfo_height(), body.winfo_reqheight())
        self.assertGreaterEqual(body.winfo_width(), body.winfo_reqwidth())
        self.assertGreater(body.winfo_height(), canvas.winfo_height())
        canvas.yview_moveto(1)
        canvas.xview_moveto(1)
        self.root.update()
        self.assertAlmostEqual(canvas.yview()[1], 1)
        self.assertAlmostEqual(canvas.xview()[1], 1)
        self.assertFalse(self.errors)


if __name__ == "__main__":
    unittest.main()
