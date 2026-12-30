"""Exercise health navigation and the privacy boundary using only synthetic reports."""
from collections import Counter
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import recovery_health_ui as ui


def english(zh, en):
    return en


def chinese(zh, en):
    return zh


def fixture(n=105, compared=True):
    def row(code, key):
        return dict(code=code, project="Private Atlas", roots=["/private/a  b", "/private/Second"],
                    id=key, other="Private Destination" if code == "moved" else "")

    entries = [row("project_missing", ""), row("moved", "private-1"), row("pending", "private-1")]
    entries += [row("lost", f"private-{i}") for i in range(2, n + 2)]
    if not n:
        entries.clear()
    summary = dict(compared=compared, desktop=2, server=3, paired=2, total=110,
                   affected=len({r["id"] for r in entries if r["id"]}),
                   expected=n + 3 if compared else 0, unchanged=2 if compared else 0,
                   counts=dict(Counter(r["code"] for r in entries)))
    return dict(summary=summary, findings=entries)


class Text(unittest.TestCase):
    def test_counts_exclude_private_values_and_count_chat_once(self):
        report = fixture()
        summary = report["summary"]
        summary["counts"]["private-hidden"] = 1000
        summary["profile"] = "private-user"
        for tr in (english, chinese):
            output = ui.counts_text(summary, tr)
            self.assertNotIn("private", output.casefold())
            self.assertIn(tr("涉及会话 106", "Chats flagged 106"), output)
            self.assertIn(tr("归属未变 2", "Unchanged 2"), output)
            self.assertIn(tr("已失去归属  105", "Now unassigned  105"), output)
            self.assertIn(tr("仅检查当前记录", "Current records only"), ui.scope(fixture(0, False)["summary"], tr))

    def test_every_finding_has_a_suggestion(self):
        row = fixture()["findings"][1]
        for key, (label, advice) in ui.NOTES.items():
            for tr in (english, chinese):
                text = ui.description(dict(row, code=key), tr)
                self.assertIn(tr(*label), text)
                self.assertIn(tr(*advice), text)
                self.assertIn("/private/a  b", text)
                self.assertIn("/private/Second", text)
                self.assertIn("Private Destination", text)
        self.assertTrue(ui.matches(row, None, "destination"))
        self.assertTrue(ui.matches(row, "moved", "second"))
        self.assertFalse(ui.matches(row, "lost", "second"))

    def test_retained_identity_detail_is_private_and_has_distinct_id_labels(self):
        report = fixture(0, False)
        for code in ("retained_identity", "retained_identity_retired"):
            report["summary"]["counts"] = {code: 1}
            row = dict(code=code, id="", project="private-old-local", roots=[], other="private-old-server")
            for tr in (english, chinese):
                detail = ui.description(row, tr)
                self.assertIn(tr("保留的桌面端 ID", "Retained Desktop ID") + "    private-old-local", detail)
                self.assertIn(tr("保留的本地服务 ID", "Retained server ID") + "    private-old-server", detail)
                counts = ui.counts_text(report["summary"], tr)
                self.assertNotIn("private-old", counts)
                self.assertIn(tr(*ui.NOTES[code][0]) + "  1", counts)


class Dialog(unittest.TestCase):
    def setUp(self):
        for name in ("tk", "ttk", "fit_screen", "scroll_form"):
            mock = patch.object(ui, name)
            mock.start()
            self.addCleanup(mock.stop)
        ui.scroll_form.return_value = Mock(), Mock()
        for name in ("Button", "Label", "Entry"):
            getattr(ui.ttk, name).side_effect = lambda *a, **kw: Mock(**kw)
        ui.tk.StringVar.return_value.get.return_value = ""
        ui.ttk.Combobox.return_value.current.return_value = 0
        tree = ui.ttk.Treeview.return_value
        tree.selection.return_value = ()
        tree.get_children.return_value = ()

        def select(key):
            tree.selection.return_value = (key,)

        tree.selection_set.side_effect = select
        self.d = ui.HealthDialog(Mock(), english, fixture())

    def text(self):
        return self.d.detail.insert.call_args.args[1]

    def test_pages_repeated_ids_and_filter(self):
        d = self.d
        self.assertEqual(len(d.visible), 100)
        self.assertEqual(d.tree.selection(), ("r0",))
        self.assertIn("Project no longer listed", self.text())
        d.render(1)
        self.assertEqual(len(d.visible), 8)
        self.assertEqual(d.tree.selection(), ("r100",))
        d.query.get.return_value = "  PRIVATE-1  "
        d.filter()
        self.assertEqual(d.page, 0)
        self.assertIn("r1", d.visible)
        self.assertIn("r2", d.visible)
        d.mode.current.return_value = d.codes.index("moved") + 1
        d.filter()
        self.assertEqual(list(d.visible), ["r1"])
        self.assertIn("Private Destination", self.text())
        d.query.get.return_value = "no matches"
        d.filter()
        self.assertFalse(d.visible)
        self.assertIn("No matches", self.text())
        self.assertNotIn("private", self.text().casefold())

    def test_copy_includes_all_categories_even_when_filtered(self):
        d = self.d
        d.query.get.return_value = "private-75"
        d.filter()
        self.assertEqual(len(d.visible), 1)
        d.window.clipboard_clear.assert_not_called()
        d.window.clipboard_append.assert_not_called()
        d.copy_counts()
        text = d.window.clipboard_append.call_args.args[0]
        self.assertNotIn("private", text.casefold())
        self.assertIn("Now unassigned  105", text)
        self.assertIn("Change pending  1", text)

    def test_empty_comparison_and_baseline_hint(self):
        for compared in (False, True):
            self.d = ui.HealthDialog(Mock(), english, fixture(0, compared))
            self.assertFalse(self.d.visible)
            self.assertIn("Open important chats" if compared else "Compare an earlier snapshot", self.text())
            self.assertEqual(self.d.current.pack.called, compared)
            self.d.prev.configure.assert_called_with(state="disabled")
            self.d.next.configure.assert_called_with(state="disabled")

    def test_actions_only_return_intent(self):
        for name, intent in [("compare", "compare"), ("save", "save"), ("current", "current"), ("done", None)]:
            d = ui.HealthDialog(Mock(), english, fixture(1))
            d.window.wait_window.side_effect = getattr(d, name).command
            self.assertEqual(d.show(), intent)
            d.window.destroy.assert_called()
            d.window.clipboard_clear.assert_not_called()


class NativeHealth(unittest.TestCase):
    def test_paging_filter_and_actions(self):
        try:
            root = ui.tk.Tk()
        except ui.tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        errors = []
        root.report_callback_exception = lambda *args: errors.append(args)
        root.update()
        d = ui.HealthDialog(root, chinese, fixture())
        d.window.geometry("620x440")
        root.update()
        self.assertEqual(d.tree.selection(), ("r0",))
        self.assertIn("原项目", d.detail.get("1.0", "end"))
        d.next.invoke()
        root.update()
        self.assertEqual(len(d.tree.get_children()), 8)
        d.mode.current(d.codes.index("moved") + 1)
        d.mode.event_generate("<<ComboboxSelected>>")
        root.update()
        self.assertEqual(d.tree.get_children(), ("r1",))
        self.assertIn("Private Destination", d.detail.get("1.0", "end"))
        d.query.set("no results")
        root.update()
        self.assertFalse(d.tree.get_children())
        self.assertIn("没有匹配项", d.detail.get("1.0", "end"))
        d.current.invoke()
        self.assertEqual(d.action, "current")
        self.assertFalse(d.query.trace_info(), "Closed dialog still owns a Tcl callback")
        d = ui.HealthDialog(root, english, fixture(0, False))
        root.update()
        self.assertIn("Compare an earlier snapshot", d.detail.get("1.0", "end"))
        d.compare.invoke()
        self.assertEqual(d.action, "compare")
        self.assertFalse(d.query.trace_info())
        self.assertFalse(errors)


if __name__ == "__main__":
    unittest.main()
