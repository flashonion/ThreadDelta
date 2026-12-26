"""View synthetic project inventories without touching a profile or clipboard."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import recovery_members_ui as ui


def english(zh, en):
    return en


def chinese(zh, en):
    return zh


def fixture():
    def row(i, status, archived=False, pending=False):
        return dict(id=f"secret-id-{i}", title=f"secret-title-{i}", cwd=f"secret-root-{i}",
                    status=status, archived=archived, pending=pending)

    first = dict(key="secret-first", kind="paired", name="Same", roots=["/secret/One", "/secret/Extra"],
                 rows=[row(1, "both"), row(2, "desktop_only", True, True), row(3, "server_only"),
                       row(4, "missing", None), row(5, "conflict"), row(6, "blocked")])
    second = dict(key="secret-second", kind="server", name="Same", roots=["/secret/Two"],
                  rows=[row(i, "server_only") for i in range(10, 115)])
    third = dict(key="secret-third", kind="unassigned", name="", roots=[], rows=[])
    last = dict(key="secret-fourth", kind="unresolved", name="", roots=[], rows=[row(7, "conflict")])
    return dict(desktop=1, server=2, paired=1, pending=1, migrationIncomplete=True, titles=True,
                projects=[first, second, third, last])


class Labels(unittest.TestCase):
    def test_names_include_root_and_kind_without_opaque_key(self):
        report = fixture()
        self.assertNotEqual(ui.folder_label("/a/b  c"), ui.folder_label("/a/b c"))
        for tr in english, chinese:
            names = [ui.project_name(i, item, tr) for i, item in enumerate(report["projects"], 1)]
            self.assertIn("/secret/One", names[0])
            self.assertIn("/secret/Two", names[1])
            self.assertIn(tr(*ui.KINDS["unresolved"]), names[-1])
            self.assertNotIn("secret-first", names[0])
            self.assertNotIn("secret", ui.overview(report, tr))

    def test_totals_count_empty_unknown_and_pending_without_metadata(self):
        rows = fixture()["projects"][0]["rows"]
        for tr in english, chinese:
            result = ui.totals(rows, tr)
            self.assertIn(tr("已归档 1", "Archived 1"), result)
            self.assertIn(tr("归档状态未知 1", "Archive unknown 1"), result)
            self.assertIn(tr("待处理 1", "Pending 1"), result)
            self.assertIn(tr("未归档 4", "Unarchived 4"), result)
            self.assertIn(tr("仅桌面端 1", "Desktop only 1"), result)
            self.assertIn(tr("仅本地服务 1", "Server only 1"), result)
            self.assertNotIn("secret", result)
            self.assertIn(tr("记录 0", "Records 0"), ui.totals([], tr))

    def test_filter_combinations_do_not_treat_unknown_as_active(self):
        rows = fixture()["projects"][0]["rows"]
        for index, n in enumerate((6, 4, 1, 5, 1, 1, 1)):
            self.assertEqual(sum(ui.matches(r, index, "", False) for r in rows), n)
        self.assertTrue(ui.matches(rows[1], 4, "id-2", False))
        self.assertTrue(ui.matches(rows[1], 2, "root-2", False))
        self.assertTrue(ui.matches(rows[1], 2, "title-2", True))
        self.assertFalse(ui.matches(rows[1], 2, "title-2", False))
        self.assertFalse(ui.matches(rows[1], 1, "id-2", True))


class Browser(unittest.TestCase):
    def setUp(self):
        for name in ("tk", "ttk", "fit_screen", "scroll_form"):
            mock = patch.object(ui, name)
            mock.start()
            self.addCleanup(mock.stop)
        ui.scroll_form.return_value = Mock(), Mock()
        for name in ("Combobox", "Button", "Label", "Entry"):
            getattr(ui.ttk, name).side_effect = lambda *a, **kw: Mock()
        ui.tk.StringVar.side_effect = lambda *a: Mock(**{"get.return_value": ""})
        ui.ttk.Treeview.return_value.selection.return_value = ()
        ui.ttk.Treeview.return_value.get_children.return_value = ()

        def combo(*args, **kwargs):
            item = Mock()
            item.current.return_value = -1
            return item

        ui.ttk.Combobox.side_effect = combo
        self.d = ui.MembersDialog(Mock(), english, "home", fixture())
        self.d.mode.current.return_value = 0

    def test_no_automatic_clipboard_and_counts_cover_full_group(self):
        d = self.d
        d.copy_counts()
        d.window.clipboard_clear.assert_not_called()
        d.projects.current.return_value = 0
        d.change()
        self.assertEqual(len(d.visible), 6)
        d.roots.set.assert_called_with("/secret/One    ·    /secret/Extra")
        d.query.get.return_value = "  TITLE-2  "
        d.filter()
        self.assertEqual(list(d.visible), ["secret-id-2"])
        d.window.clipboard_append.assert_not_called()
        d.copy_counts()
        text = d.window.clipboard_append.call_args.args[0]
        self.assertIn("Records 6", text)
        self.assertNotIn("secret", text)

    def test_pages_search_details_and_filter_reset(self):
        d = self.d
        d.projects.current.return_value = 1
        d.change()
        self.assertEqual(len(d.visible), 100)
        d.render(1)
        self.assertEqual(len(d.visible), 5)
        d.tree.selection.return_value = ("secret-id-113",)
        d.describe()
        self.assertIn("secret-root-113", d.detail.insert.call_args.args[1])
        d.query.get.return_value = "secret-id-10"
        d.filter()
        self.assertEqual(d.page, 0)
        self.assertEqual(len(d.visible), 11)
        self.assertNotIn("secret-root-113", d.detail.insert.call_args.args[1])
        d.query.get.return_value = ""
        d.projects.current.return_value = 2
        d.change()
        self.assertFalse(d.visible)
        self.assertIn("no local chat records", d.detail.insert.call_args.args[1])


class NativeMembers(unittest.TestCase):
    def test_browse_archived_and_switch_between_same_name_projects(self):
        try:
            root = ui.tk.Tk()
        except ui.tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        errors = []
        root.report_callback_exception = lambda *args: errors.append(args)
        root.update()
        d = ui.MembersDialog(root, chinese, "home", fixture())
        d.window.geometry("620x440")
        root.update()
        self.assertIsNone(d.current)
        self.assertTrue(d.copy.instate(["disabled"]))

        def choose(widget, index):
            widget.current(index)
            widget.event_generate("<<ComboboxSelected>>")
            root.update()

        choose(d.projects, 0)
        self.assertEqual(len(d.tree.get_children()), 6)
        choose(d.mode, 2)
        self.assertEqual(d.tree.get_children(), ("secret-id-2",))
        d.tree.selection_set("secret-id-2")
        root.update()
        self.assertIn("secret-title-2", d.detail.get("1.0", "end"))
        self.assertEqual(d.tree.set("secret-id-2", "archive"), "已归档")
        d.query.set("no matches")
        self.assertFalse(d.tree.get_children())
        choose(d.projects, 1)
        self.assertEqual(d.query.get(), "")
        self.assertEqual(d.mode.current(), 0)
        self.assertEqual(len(d.tree.get_children()), 100)
        d.next.invoke()
        self.assertEqual(len(d.tree.get_children()), 5)
        d.prev.invoke()
        self.assertEqual(len(d.tree.get_children()), 100)
        choose(d.projects, 2)
        self.assertFalse(d.tree.get_children())
        self.assertNotIn("secret", d.detail.get("1.0", "end"))
        d.close()
        self.assertFalse(errors)


if __name__ == "__main__":
    unittest.main()
