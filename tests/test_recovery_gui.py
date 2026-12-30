"""Exercise the bilingual review and recovery screens without any real profile."""
from concurrent.futures import Future
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import recovery_gui as ui


class Version(unittest.TestCase):
    def test_header_matches_packaged_version(self):
        root = Path(__file__).resolve().parents[1]
        info = (root / "windows" / "version.txt").read_text(encoding="utf-8")
        for field in ("ProductVersion", "FileVersion"):
            self.assertIn(f'StringStruct("{field}", "{ui.APP_VERSION}")', info)


class Failure(Exception):
    pass


def preview(name="new", n=39):
    return dict(target=name, name="Atlas", server="app-" + name, roots=["C:/Work/Atlas"],
                pending=n-1, kept=1, token="snapshot-" + name,
                entries=[dict(id=f"test-{i:03}", evidence="prior" if i < 21 else "hint",
                              state="kept" if i == 0 else "pending") for i in range(n)])


def result(status, count=39, phase=None):
    return dict(folder="test-batch", status=status, total=39, verified=count, phase=phase or status)


class GuiTests(unittest.TestCase):
    def setUp(self):
        # Simulate the display while exercising real button and worker callbacks.
        for name in ("ttk", "tk", "filedialog", "messagebox", "ThreadPoolExecutor"):
            mocked = patch.object(ui, name)
            mocked.start()
            self.addCleanup(mocked.stop)
        for name in ["Frame", "Label", "Button", "Checkbutton", "Combobox", "Entry", "Scrollbar"]:
            getattr(ui.ttk, name).side_effect = lambda *a, **kw: Mock()
        ui.tk.Text.side_effect = lambda *a, **kw: Mock()
        self.root, self.backend = Mock(), Mock(RecoveryError=Failure)
        self.app = ui.Assistant(self.root, self.backend)
        self.app.chinese = False
        self.app.ack.get.return_value = False
        self.app.ack.set.side_effect = lambda v: setattr(self.app.ack.get, "return_value", v)
        self.app.pool.submit.side_effect = lambda *a: Future()
        self.assertFalse(self.backend.mock_calls)
        self.folder("home", "test-home")

    def folder(self, key, path):
        ui.filedialog.askdirectory.return_value = path
        self.app.pick(key)

    def load(self, *choices):
        ui.filedialog.askopenfilename.return_value = "private.json"
        self.app.pick("checklist")
        self.assertTrue(self.app.busy)
        self.finish(list(choices))

    def finish(self, response):
        _, callback, op, future = self.root.after.call_args.args
        callback(op, future)
        self.assertTrue(self.app.busy)
        if isinstance(response, Exception):
            future.set_exception(response)
        else:
            future.set_result(response)
        callback(op, future)
        self.assertFalse(self.app.busy)
        self.assertFalse(self.app.ack.get())

    def enabled(self, button):
        return button.configure.call_args.kwargs["state"] == "normal"

    def consent(self):
        self.app.ack.set(True)
        self.app.controls()

    def text(self):
        return "".join(c.args[1] for c in self.app.detail.insert.call_args_list)

    def test_read_only_audit_clears_review_and_consent(self):
        a = self.app
        self.load(preview())
        self.consent()
        self.assertTrue(self.enabled(a.primary))
        a.audit_ids()
        self.assertFalse(self.enabled(a.audit))
        self.assertEqual(a.pool.submit.call_args.args, (self.backend.audit_targets, Path("test-home")))
        choices = [preview()]
        with patch.object(ui, "AuditDialog") as dialog:
            self.finish(choices)
            dialog.assert_called_once_with(self.root, a.tr, Path("test-home"), choices)
            dialog.return_value.show.assert_called_once()
        self.assertTrue(self.enabled(a.audit))
        self.assertFalse(self.enabled(a.primary))
        self.assertFalse(self.enabled(a.confirm))
        self.assertIsNone(a.selection)
        self.assertIsNone(a.paths["checklist"])
        a.run("apply")
        self.assertEqual(a.pool.submit.call_count, 2)

    def test_unavailable_audit_does_not_launch_dialog(self):
        a = self.app
        with patch.object(ui, "AuditDialog") as dialog:
            a.audit_ids()
            self.finish(Failure("Quit Codex."))
            dialog.assert_not_called()
        self.assertTrue(a.error)
        self.assertFalse(self.enabled(a.primary))
        self.assertTrue(self.enabled(a.audit))

    def test_browse_chats_cannot_arm_a_restore(self):
        a = self.app
        self.load(preview())
        self.consent()
        a.titles.get.return_value = True
        a.browse_members()
        self.assertFalse(self.enabled(a.members))
        self.assertEqual(a.pool.submit.call_args.args, (self.backend.members, Path("test-home"), True))
        a.titles.set.assert_called_with(False)
        report = dict(projects=[])
        with patch.object(ui, "MembersDialog") as dialog:
            self.finish(report)
            dialog.assert_called_once_with(self.root, a.tr, Path("test-home"), report)
            dialog.return_value.show.assert_called_once()
        self.assertTrue(self.enabled(a.members))
        self.assertFalse(self.enabled(a.primary))
        self.assertIsNone(a.selection)
        self.assertIsNone(a.paths["checklist"])
        a.run("apply")
        self.assertEqual(a.pool.submit.call_count, 2)

    def test_folder_review_starts_without_baseline_and_disarms_old_preview(self):
        a = self.app
        self.load(preview())
        self.consent()
        dialog_calls = ui.filedialog.askopenfilename.call_count
        a.titles = Mock()  # Separate the simulated title variable from consent.
        a.titles.get.return_value = True
        a.find_chats(folder_review=True)
        self.assertEqual(ui.filedialog.askopenfilename.call_count, dialog_calls)
        self.assertEqual(a.pool.submit.call_args.args, (self.backend.scan_folders, Path("test-home"), True))
        self.assertFalse(self.enabled(a.folders))
        self.assertFalse(self.enabled(a.primary))
        choices = [dict(preview(), folderReview=True)]
        with patch.object(ui, "Picker") as dialog:
            dialog.return_value.show.return_value = None
            self.finish(choices)
            dialog.assert_called_once_with(self.root, a.tr, choices, False)
        self.assertIsNone(a.selection)
        self.assertIsNone(a.paths["checklist"])
        self.assertTrue(self.enabled(a.folders))
        self.assertFalse(self.enabled(a.primary))

    def test_folder_review_previews_only_explicit_destination(self):
        a = self.app
        # The picker returns the selected target's Desktop and exact server ID.
        plan = {"entries": [{"id": "test-001", "evidence": "hint"}]}
        chosen = dict(preview("new", n=2), folderReview=True)
        a.find_chats(folder_review=True)
        with patch.object(ui, "Picker") as dialog:
            dialog.return_value.show.return_value = (plan, "new", "app-new")
            _, callback, op, future = self.root.after.call_args.args
            future.set_result([chosen])
            callback(op, future)
            dialog.assert_called_once_with(self.root, a.tr, [chosen], False)
            a.pool.submit.assert_called_with(self.backend.preview, Path("test-home"), plan)
        other = preview("other", n=2)
        wrong_server = dict(preview("new", n=2), server="different")
        self.finish([other, wrong_server])
        self.assertIsNone(a.choice)
        self.consent()
        self.assertFalse(self.enabled(a.primary))
        a.run("preview")
        self.finish([other, chosen])
        self.assertEqual(a.choice["server"], "app-new")
        self.assertFalse(self.enabled(a.primary))
        self.consent()
        a.run("apply")
        a.pool.submit.assert_called_with(self.backend.apply, Path("test-home"), plan, "new", "snapshot-new")
        self.finish(result("restored", count=1))

    def test_health_discards_consent_and_returns_to_report_after_cancel(self):
        a = self.app
        self.load(preview())
        self.consent()
        a.read_only("health")
        self.assertEqual(a.pool.submit.call_args.args, (self.backend.health, Path("test-home")))
        self.assertFalse(self.enabled(a.health))
        with patch.object(ui, "HealthDialog") as dialog:
            dialog.return_value.show.side_effect = ["compare", "save", None]
            ui.filedialog.askopenfilename.return_value = ""
            ui.filedialog.asksaveasfilename.return_value = ""
            self.finish({})
            self.assertEqual(dialog.call_count, 3)
        self.assertTrue(self.enabled(a.health))
        self.assertFalse(self.enabled(a.primary))
        self.assertIsNone(a.paths["checklist"])
        self.assertEqual(a.pool.submit.call_count, 2)

    def test_batch_review_and_restart(self):
        a = self.app
        self.load(preview())
        self.assertIn("C:/Work/Atlas", self.text())
        self.assertIn("app-new", self.text())
        self.assertIn("Folder hint", self.text())
        self.assertIn(".threaddelta-recovery", self.text())
        self.assertEqual(self.text().count("test-"), 39)
        a.switch_language()
        self.assertIn("目录线索", self.text())
        self.assertFalse(self.enabled(a.primary))
        a.run("apply")
        self.assertFalse(a.busy)
        self.consent()
        self.assertTrue(self.enabled(a.primary))
        a.run("apply")
        a.run("apply")
        self.assertEqual(a.pool.submit.call_count, 2)
        a.pool.submit.assert_called_with(self.backend.apply, Path("test-home"),
                                         Path("private.json"), "new", "snapshot-new")
        a.close()
        self.root.destroy.assert_not_called()
        self.finish(result("restored"))
        self.assertTrue(a.history)
        self.assertEqual(a.paths["folder"], Path("test-batch"))
        self.assertFalse(self.enabled(a.undo))
        self.consent()
        a.run("verify")
        a.pool.submit.assert_called_with(self.backend.verify, Path("test-home"), Path("test-batch"))
        self.finish(result("restored"))
        self.assertIn("39 / 39", self.text())

    def test_ambiguous_target_and_stale_consent(self):
        a = self.app
        self.load(preview("one"), preview("two"))
        self.assertIsNone(a.choice)
        a.combo.current.return_value = 1
        a.select_target(Mock(widget=a.combo))
        self.assertEqual(a.choice["token"], "snapshot-two")
        self.consent()
        a.combo.current.return_value = 0
        a.select_target(Mock(widget=a.combo))
        self.assertFalse(self.enabled(a.primary))
        self.load(preview(n=1))
        self.assertFalse(self.enabled(a.primary))
        self.load()
        self.assertIsNone(a.choice)
        self.assertIn("No eligible", self.text())

    def test_interruption_resume_and_selective_undo(self):
        a = self.app
        self.load(preview())
        self.consent()
        a.run("apply")
        interrupted = Failure("Interrupted")
        interrupted.folder = "test-batch"
        self.finish(interrupted)
        self.assertIn("Interrupted", self.text())
        self.assertTrue(a.history)
        self.folder("folder", "old-batch")
        self.consent()
        self.assertFalse(self.enabled(a.resume))
        a.run("verify")
        self.finish(result("partial", 13, "prepared"))
        self.consent()
        self.assertTrue(self.enabled(a.resume))
        a.run("resume")
        a.pool.submit.assert_called_with(self.backend.resume, Path("test-home"), Path("old-batch"), "prepared")
        self.finish(result("restored"))
        self.consent()
        self.assertFalse(self.enabled(a.undo))
        a.run("verify")
        self.finish(result("restored"))
        self.consent()
        self.assertTrue(self.enabled(a.undo))
        ui.messagebox.askyesno.return_value = False
        a.run("undo")
        self.assertFalse(a.busy)
        ui.messagebox.askyesno.return_value = True
        a.run("undo")
        self.finish(result("reverted", 1))
        self.assertIn("Batch reverted", self.text())
        self.consent()
        self.assertFalse(self.enabled(a.undo))
        self.folder("home", "another-home")
        self.assertIsNone(a.paths["folder"])

    def test_resume_and_undo_require_confirmed_phase(self):
        a = self.app
        a.switch_page(True)
        self.folder("folder", "test-batch")
        for phase in ["prepared", "undoing", "restored", "reverted"]:
            for status in ["restored", "partial", "reverted"]:
                with self.subTest(phase=phase, status=status):
                    self.consent()
                    a.run("verify")
                    self.finish(result(status, {"restored": 39, "partial": 22, "reverted": 1}[status], phase))
                    self.assertFalse(self.enabled(a.resume))
                    self.assertFalse(self.enabled(a.undo))
                    self.consent()
                    self.assertEqual(self.enabled(a.undo), status == phase == "restored")
                    self.assertEqual(self.enabled(a.resume), phase in ("prepared", "undoing"))
                    if phase == "undoing":
                        self.assertIn("finish undoing", self.text())
                    if phase == "prepared":
                        self.assertIn("finish restoring", self.text())
                    if status == "reverted" and phase == "restored":
                        self.assertNotIn("Batch reverted", self.text())
                        self.assertIn("No completed undo", self.text())
        self.consent()
        a.run("verify")
        self.finish(result("reverted", 1, "undoing"))
        self.consent()
        a.run("resume")
        a.pool.submit.assert_called_with(self.backend.resume, Path("test-home"), Path("test-batch"), "undoing")
        self.finish(result("reverted", 1))

    def test_private_snapshot_is_independent_and_opt_in(self):
        a = self.app
        a.paths["home"] = None
        ui.filedialog.askdirectory.return_value = "offline"
        ui.filedialog.asksaveasfilename.return_value = "private.json"
        ui.messagebox.askyesnocancel.return_value = None
        a.snapshot()
        self.assertFalse(a.busy)
        self.assertFalse(a.pool.submit.called)
        self.assertEqual(ui.messagebox.askyesnocancel.call_args.kwargs["default"], "no")
        for choice in (False, True):
            ui.messagebox.askyesnocancel.return_value = choice
            a.snapshot()
            self.assertTrue(a.busy)
            self.assertFalse(self.enabled(a.export))
            a.pool.submit.assert_called_with(self.backend.export_snapshot, Path("offline"), Path("private.json"), choice)
            self.finish(dict(file="private.json", desktop=True, server=False))
            self.assertTrue(self.enabled(a.export))
            self.assertIn("one store", ui.messagebox.showinfo.call_args.args[1])
        self.assertIsNone(a.paths["home"])
        a.snapshot()
        self.finish(Failure("Not a standalone database"))
        self.assertIn("Not a standalone", ui.messagebox.showerror.call_args.args[1])
        self.assertTrue(self.enabled(a.export))

    def test_rehearsal_never_receives_selected_paths(self):
        a = self.app
        self.load(preview())
        self.consent()
        a.submit("rehearsal")
        a.pool.submit.assert_called_with(self.backend.rehearsal)
        self.assertFalse(self.enabled(a.demo))
        self.finish(dict(verified=39, controls=2, undone=39))
        self.assertIn("39/39", ui.messagebox.showinfo.call_args.args[1])
        self.assertIsNotNone(a.choice)
        self.assertFalse(self.enabled(a.primary))
        self.assertTrue(self.enabled(a.demo))
        a.submit("rehearsal")
        self.finish(Failure("demo error"))
        self.assertTrue(ui.messagebox.showerror.called)

    def test_worker_failure_unlocks_controls(self):
        a = self.app
        self.load(preview())
        self.consent()
        a.run("apply")
        self.finish(OSError("private details"))
        self.assertIsNone(a.choice)
        self.assertNotIn("private details", self.text())
        self.assertTrue(self.enabled(a.preview))
        a.pool.submit.side_effect = RuntimeError()
        a.run("preview")
        self.assertFalse(a.busy)
        self.assertTrue(self.enabled(a.preview))


class TkDisplayTests(unittest.TestCase):
    def test_widgets_when_display_available(self):
        try:
            root = ui.tk.Tk()
        except ui.tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        root.withdraw()
        import recovery
        a = ui.Assistant(root, recovery)
        self.addCleanup(a.pool.shutdown)
        a.chinese = False
        a.build()
        with patch.object(ui.messagebox, "showinfo") as info, patch.object(ui.messagebox, "showerror") as error:
            a.demo.invoke()
            end = time.monotonic() + 20
            while a.busy and time.monotonic() < end:
                root.update()
                time.sleep(0.01)
            error.assert_not_called()
            info.assert_called_once()
            self.assertIn("39/39", info.call_args.args[1])
        a.choices, a.index = [preview()], 0
        a.build()
        root.update_idletasks()
        self.assertEqual(a.detail.get("1.0", "end").count("test-"), 39)
        a.switch_language()
        a.switch_page(True)
        root.update_idletasks()
        self.assertTrue(a.primary.instate(["disabled"]))


if __name__ == "__main__":
    unittest.main()
