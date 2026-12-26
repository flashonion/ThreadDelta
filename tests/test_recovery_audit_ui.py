"""Run the audit controls without touching a user profile or the system clipboard."""
from concurrent.futures import Future
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import recovery_audit_ui as ui


def english(zh, en):
    return en


def chinese(zh, en):
    return zh


TARGETS = [dict(name="Atlas", target="desk-" + i, server="local-" + i, roots=["C:/Private/" + i])
           for i in ("one", "two")]


def report(statuses):
    counts = {key: statuses.count(key) for key in ui.recovery_audit.STATUSES}
    rows = [dict(id=f"private-{i}", status=s) for i, s in enumerate(statuses)]
    return dict(counts=counts, total=len(rows), rows=rows, extras=3, fileCheck=False)


class AuditPresentation(unittest.TestCase):
    def test_bilingual_counts_exclude_private_fields(self):
        self.assertEqual(set(ui.STATUS), set(ui.recovery_audit.STATUSES))
        result = report(["verified"] * 33 + list(ui.recovery_audit.STATUSES[1:]))
        result["counts"]["private-field"] = 99
        result["project"] = "private-project"
        for tr, note in ((english, "Check the files separately"), (chinese, "另行确认原文件")):
            text = ui.counts_text(result, tr)
            self.assertIn("33 / 39", text)
            self.assertIn(note, text)
            self.assertIn(tr("清单外另有关联 3 条", "3 other IDs"), text)
            self.assertNotIn("private", text)
            for key in ui.recovery_audit.STATUSES[1:]:
                self.assertIn(tr(*ui.STATUS[key]), text)
        result["fileCheck"] = True
        self.assertNotIn("Check the files separately", ui.summary(result, english))

    def test_error_guidance(self):
        self.assertIn("重复", ui.explain(ui.RecoveryError("Unexpected or duplicate thread ID."), chinese))
        self.assertIn("10,000", ui.explain(ui.RecoveryError(
            "Select a checklist containing 1 to 10,000 reviewed chats."), english))
        self.assertIn("重新打开", ui.explain(ui.RecoveryError(
            "The selected project changed. Reload the project list and try again."), chinese))
        self.assertNotIn("private", ui.explain(OSError("private-path"), english))


class AuditControls(unittest.TestCase):
    def setUp(self):
        for name in ("tk", "ttk", "fit_screen", "scroll_form", "ThreadPoolExecutor"):
            mocked = patch.object(ui, name)
            mocked.start()
            self.addCleanup(mocked.stop)
        ui.scroll_form.return_value = Mock(), Mock()
        ui.ttk.Button.side_effect = lambda *a, **kw: Mock()
        ui.ttk.Combobox.return_value.current.return_value = -1
        self.dialog = d = ui.AuditDialog(Mock(), english, "home", TARGETS)
        d.paste.get.return_value = "private-0\nprivate-1"
        d.pool.submit.side_effect = lambda *args: Future()

    def test_target_required_and_busy_while_running(self):
        d = self.dialog
        d.start()
        d.pool.submit.assert_not_called()
        d.projects.current.return_value = 1
        d.change()
        d.start()
        d.start()
        d.close()
        self.assertTrue(d.busy)
        d.window.destroy.assert_not_called()
        d.pool.submit.assert_called_once_with(ui.recovery_audit.check, "home", "desk-two", "local-two",
                                               ["C:/Private/two"], "private-0\nprivate-1")
        _, poll, future = d.window.after.call_args.args
        poll(future)
        self.assertTrue(d.busy)
        future.set_result(report(["verified", "detached"]))
        poll(future)
        self.assertFalse(d.busy)
        d.issues_only.set.assert_called_with(True)
        d.window.clipboard_clear.assert_not_called()
        d.window.clipboard_append.assert_not_called()
        d.copy_counts()
        d.window.clipboard_append.assert_called_once_with(ui.counts_text(d.result, english))
        d.modified(None)
        self.assertIsNone(d.result)
        d.copy_counts()
        self.assertEqual(d.window.clipboard_append.call_count, 1)
        d.close()
        d.pool.shutdown.assert_called_once()
        d.window.destroy.assert_called_once()

    def test_worker_failure_leaves_no_stale_result(self):
        d = self.dialog
        d.result = report(["verified"])
        d.projects.current.return_value = 0
        d.start()
        self.assertIsNone(d.result)
        _, poll, future = d.window.after.call_args.args
        future.set_exception(ui.RecoveryError("Unexpected or duplicate thread ID."))
        poll(future)
        self.assertFalse(d.busy)
        self.assertIn("duplicate", d.info.configure.call_args.kwargs["text"])
        d.copy_counts()
        d.window.clipboard_clear.assert_not_called()

    def test_search_filters_rows_without_changing_overall_counts(self):
        d = self.dialog
        d.result = report(["verified", "detached", "wrong_project"])
        d.query.get.return_value = "  PRIVATE-  "
        d.issues_only.get.return_value = True
        d.filter()
        self.assertEqual([call.kwargs["iid"] for call in d.tree.insert.call_args_list],
                         ["private-1", "private-2"])
        d.tree.insert.reset_mock()
        d.query.get.return_value = "PRIVATE-0"
        d.filter()
        d.tree.insert.assert_not_called()
        d.issues_only.get.return_value = False
        d.filter()
        self.assertEqual(d.tree.insert.call_args.kwargs["values"], ("private-0", "Membership verified"))
        d.copy_counts()
        self.assertIn("1 / 3", d.window.clipboard_append.call_args.args[0])


class NativeAudit(unittest.TestCase):
    def test_filter_and_invalidate(self):
        try:
            root = ui.tk.Tk()
        except ui.tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        errors = []
        root.report_callback_exception = lambda *args: errors.append(args)
        root.update()
        d = ui.AuditDialog(root, chinese, "home", TARGETS)
        self.addCleanup(d.pool.shutdown)
        self.assertEqual(d.projects.current(), -1)
        d.projects.current(0)
        d.projects.event_generate("<<ComboboxSelected>>")
        d.paste.insert("1.0", "private-0\nprivate-1\nprivate-2")
        root.update()
        self.assertFalse(d.run.instate(["disabled"]))
        future = Future()
        future.set_result(report(["verified", "detached", "wrong_project"]))
        d.poll(future)
        self.assertEqual(d.tree.get_children(), ("private-1", "private-2"))
        d.query.set("PRIVATE-0")
        self.assertEqual(d.tree.get_children(), ())
        d.issues_only.set(False)
        self.assertEqual(d.tree.get_children(), ("private-0",))
        self.assertEqual(d.tree.set("private-0", "status"), "归属一致")
        d.projects.current(1)
        d.projects.event_generate("<<ComboboxSelected>>")
        root.update()
        self.assertEqual(d.tree.get_children(), ())
        self.assertTrue(d.copy.instate(["disabled"]))
        future = Future()
        future.set_result(report(["verified"] * 3))
        d.poll(future)
        self.assertEqual(len(d.tree.get_children()), 3)
        d.paste.delete("1.0", "end")
        root.update()
        self.assertTrue(d.run.instate(["disabled"]))
        self.assertTrue(d.copy.instate(["disabled"]))
        self.assertIsNone(d.result)
        d.close()
        self.assertFalse(errors)


if __name__ == "__main__":
    unittest.main()
