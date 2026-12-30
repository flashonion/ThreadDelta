"""Read-only project health overview. Only the parent handles file selection."""
import tkinter as tk
from tkinter import ttk

from recovery_members_ui import folder_label
from recovery_picker import watch_writes, fit_screen, scroll_form


PAGE = 100
# A displayed category and an actionable suggestion for each diagnostic.
NOTES = {
    "project_missing": (
        ("项目记录消失", "Project no longer listed"),
        ("两份本地目录均未找到原项目。请核实数据目录，再检查原文件夹和会话是否仍在。",
         "Neither catalog lists the original project. Confirm the profile, then check its folders and chats.")),
    "sidebar_order_missing": (
        ("侧栏排序缺少项目", "Project missing from sidebar order"),
        ("两份本地项目记录已配对，但已保存的 project-order 列表中找不到桌面端项目 ID。请在 Codex 中确认侧栏和会话能否打开；无需据此重复恢复。",
         "The project is paired in both stores, but its Desktop ID is absent from the saved project-order list. Check the sidebar and open the chats in Codex before considering any further recovery.")),
    "sidebar_order_duplicate": (
        ("侧栏排序重复项目", "Duplicate project in sidebar order"),
        ("已保存的 project-order 多次引用同一项目。请核对实际侧栏显示；此提示不代表会话丢失。",
         "The saved project-order list repeats this project's ID. Check the actual sidebar. This finding does not establish lost chats.")),
    "sidebar_order_unreadable": (
        ("侧栏排序暂无法核对", "Sidebar order could not be checked"),
        ("现有 project-order 数据格式无法识别。其他项目及会话核对仍然有效，请在 Codex 中单独确认显示。",
         "The saved project-order format is unsupported. Other project and chat checks still apply. Verify display in Codex separately.")),
    "retired_provisioning": (
        ("发现旧云端退休记录", "Retired cloud provisioning record found"),
        ("当前本地项目 ID 仍被退休记录引用。此提示无法判断账户、触发原因或重启后是否再次失去归属。保留独立备份，并在 Codex 中核对重启后的项目及会话。",
         "A retired provisioning record references this local project ID. This cannot establish the account, cause or behavior on restart. Keep a separate backup and recheck the project and chats in Codex after restarting.")),
    "retained_identity": (
        ("项目未注册，原 ID 映射仍在", "Unregistered project with retained ID mapping"),
        ("两份目录均未列出这对 ID，桌面端映射和服务端创建键仍一致。可能是正常删除留下的记录。保留备份，查找较早的项目及会话清单，切勿仅凭这两条 ID 推断原归属。",
         "Neither catalog lists these IDs. The current-host Desktop mapping and server creation key still agree. An intentional deletion can leave these records too. Keep a backup and find earlier project and chat records; the IDs do not establish prior membership.")),
    "retained_identity_retired": (
        ("项目未注册，另有退休记录", "Unregistered project with retained IDs and retirement record"),
        ("两份目录均未列出这对 ID；桌面端映射和服务端创建键一致，退休记录也引用了该本地 ID。保留原数据和日志，核对独立旧记录。此检查不能确认删除原因或恢复原云端关联。",
         "Neither catalog lists these IDs. A Desktop mapping agrees with the server creation key, and a retired record references this local ID. Preserve the original data and journals and compare independent earlier records. This does not establish the cause or restore a cloud association.")),
    "provisioning_unreadable": (
        ("部分退休记录无法核对", "Provisioning record check incomplete"),
        ("有文件无法按支持的格式读取。其他项目和会话的核对仍然有效。无需移动或删除这些记录。",
         "Some records could not be read in the supported format. Other project and chat checks still apply. There is no need to move or delete these records.")),
    "name_collision": (
        ("同名项目目录不同", "Same name, different folders"),
        ("这些项目显示同名，使用的文件夹却不同。请核对下面的完整路径，再决定打开哪个项目。仅凭同名无法判断是否重复。",
         "Check the full paths below before choosing a project. These projects can share a name and still be separate workspaces.")),
    "roots_changed": (
        ("项目目录有变", "Project folders changed"),
        ("对照早期快照核实文件夹及其顺序，确认是否曾移动项目或更换电脑。",
         "Check the folder paths and their order against the earlier snapshot. Account for any move to another computer.")),
    "lost": (
        ("已失去归属", "Now unassigned"),
        ("这条会话原有项目归属。请在 Codex 中打开会话，核实原目录和目标项目。",
         "This chat previously belonged to a project. Open it in Codex and confirm the original folder and intended project.")),
    "missing": (
        ("缺少会话记录", "Missing chat record"),
        ("本地服务中找不到这条会话记录。请检查原始文件和备份，聊天正文可能仍在。",
         "The local server has no matching chat record. Check the original files and backups. The transcript may still exist.")),
    "moved": (
        ("归属已变更", "Project changed"),
        ("核实是否曾主动移动会话。遇到同名项目时，请在「只读浏览项目会话」里核对文件夹。",
         "Check whether you moved this chat intentionally. Use Browse chats to distinguish projects with the same name by folder.")),
    "conflict": (
        ("归属冲突", "Conflicting records"),
        ("核对两端的项目和待处理状态。请保留备份，确认冲突原因后再考虑恢复。",
         "Check the project in both stores and look for pending changes. Keep a backup and resolve the discrepancy before restoring.")),
    "desktop_only": (
        ("仅桌面端有关联", "Desktop assignment only"),
        ("本地服务尚未显示相同归属。请核对桌面端显示的项目及待处理状态。",
         "The local server lacks the same assignment. Check which project Desktop shows and whether changes are pending.")),
    "server_only": (
        ("仅本地服务有关联", "Server assignment only"),
        ("桌面端尚未显示相同归属。请核对项目目录和迁移状态，避免重复创建项目。",
         "Desktop lacks the same assignment. Check the project folders and migration state before creating another project.")),
    "pending": (
        ("待处理", "Change pending"),
        ("有待处理的迁移或工作区变更。待 Codex 完成处理并完全退出后重新核对。",
         "A migration or workspace update is pending. Check again after Codex finishes and fully exits.")),
    "unpaired_desktop": (
        ("桌面端项目未配对", "Unpaired Desktop project"),
        ("此项目无法与本地服务项目唯一对应。请核对数据目录、项目映射和文件夹顺序。",
         "No unique server match. Check the profile, project mapping and folder order before making changes.")),
    "unpaired_server": (
        ("本地服务项目未配对", "Unpaired server project"),
        ("此项目无法与桌面端项目唯一对应。请检查桌面端项目列表和文件夹顺序。",
         "No unique Desktop match. Check the Desktop project list and folder order before making changes.")),
    "incomplete": (
        ("迁移尚未完成", "Incomplete migration"),
        ("本机记录显示会话归属迁移尚未完成。可先筛选待处理项，稍后再核对。",
         "This host reports incomplete chat assignment migration. Review pending changes and check again later.")),
    "unknown": (
        ("原归属待核实", "Inconclusive history"),
        ("现有证据不足以确认归属变化。请核对同一数据目录的其他早期快照。",
         "The records are insufficient to confirm a change. Try another earlier snapshot from the same profile.")),
    "unsupported": (
        ("暂无法核实", "Unsupported record"),
        ("远程、子会话或内部记录可能无法在本机核实。请在来源设备或应用中检查。",
         "Remote, child or internal records can require a separate check. Inspect them on the originating device or in the app.")),
}


def overview(summary, tr):
    d, s, p = (summary[key] for key in ("desktop", "server", "paired"))
    n, a = summary["total"], summary["affected"]
    return tr(f"桌面端项目 {d}   ·   本地服务项目 {s}   ·   已配对 {p}   ·   当前会话 ID {n}   ·   涉及会话 {a}",
              f"Desktop projects {d}   ·   Server projects {s}   ·   Paired {p}   ·   Current IDs {n}   ·   Chats flagged {a}")


def scope(summary, tr):
    if summary["compared"]:
        n, k = summary["expected"], summary["unchanged"]
        text = tr(f"已对比早期记录   ·   原有归属 {n} 条   ·   归属未变 {k} 条",
                  f"Compared with earlier records   ·   Prior memberships {n}   ·   Unchanged {k}")
        if n and summary.get("overlap") == 0:
            text += tr("\n没有重合的会话 ID。请先确认快照与当前数据目录属于同一份资料。",
                       "\nNo chat IDs overlap. Check that the snapshot came from this profile.")
        return text
    return tr("仅检查当前记录。选择早期快照可核实之前的归属。",
              "Current records only. Compare an earlier snapshot to check prior memberships.")


def counts_text(summary, tr):
    # Only use named counts and static labels. Never include paths or the search term.
    lines = [scope(summary, tr), overview(summary, tr)]
    for key, (label, _) in NOTES.items():
        n = summary["counts"].get(key, 0)
        if n:
            lines.append(f"{tr(*label)}  {n}")
    return "\n".join(lines)


def description(row, tr):
    label, tip = NOTES[row["code"]]
    lines = [tr(*label) + "    " + tr(*tip)]
    historical = row["code"] in ("project_missing", "lost", "moved", "roots_changed", "unknown")
    project = ("原项目", "Earlier project") if historical else ("项目", "Project")
    other = ("当前项目", "Current project") if historical else ("另一条记录", "Other record")
    if row["code"] == "name_collision":
        other = ("其他同名项目", "Other projects with this name")
    if row["code"] in ("retained_identity", "retained_identity_retired"):
        project, other = ("保留的桌面端 ID", "Retained Desktop ID"), ("保留的本地服务 ID", "Retained server ID")
    for value, caption in ((row["id"], ("会话 ID", "Chat ID")), (row["project"], project)):
        if value:
            lines.append(f"{tr(*caption)}    {folder_label(value)}")
    for root in row["roots"]:
        lines.append(tr("文件夹", "Folder") + "    " + folder_label(root))
    if row["other"]:
        lines.append(f"{tr(*other)}    {folder_label(row['other'])}")
    return "\n".join(lines)


def matches(row, code, query):
    return (not code or row["code"] == code) and (not query or any(
        query in value.casefold() for value in (row["project"], row["other"], row["id"], *row["roots"])))


class HealthDialog:
    def __init__(self, parent, tr, report):
        self.tr, self.report, self.action = tr, report, None
        summary = report["summary"]
        self.codes = list(dict.fromkeys(row["code"] for row in report["findings"]))
        w = self.window = tk.Toplevel(parent)
        w.title("ThreadDelta · " + tr("项目健康检查（只读）", "Project health (read-only)"))
        w.transient(parent)
        w.protocol("WM_DELETE_WINDOW", self.close)
        w.bind("<Escape>", lambda event: self.close())
        fit_screen(w, 940, 715)
        _, f = scroll_form(w, (18, 12))
        f.columnconfigure(0, weight=1)
        f.rowconfigure(5, weight=1)
        ttk.Label(f, text=scope(summary, tr), foreground="#086655", font=("TkDefaultFont", 12, "bold"),
                  wraplength=785).grid(row=0, sticky="w")
        ttk.Label(f, text=overview(summary, tr), wraplength=785).grid(row=1, sticky="w", pady=(4, 0))
        ttk.Label(f, wraplength=785, text=tr(
            "一条会话可能有多项提示。归档和未归属本身都很常见。这里只核对本地记录。",
            "A chat can have several findings. Archived and unassigned chats can be normal. Local records only."
        )).grid(row=2, sticky="w", pady=(2, 8))
        actions = ttk.Frame(f)
        actions.grid(row=3, sticky="ew", pady=(0, 10))
        self.compare = ttk.Button(actions, text=tr("对比早期快照…", "Compare earlier snapshot…"),
                                  command=lambda: self.close("compare"), style="Go.TButton")
        self.compare.pack(side="left")
        self.save = ttk.Button(actions, text=tr("保存当前快照…", "Save baseline…"),
                               command=lambda: self.close("save"))
        self.save.pack(side="left", padx=6)
        self.current = ttk.Button(actions, text=tr("仅看当前", "Current only"),
                                  command=lambda: self.close("current"))
        if summary["compared"]:
            self.current.pack(side="left")
        bar = ttk.Frame(f)
        bar.grid(row=4, sticky="ew", pady=(0, 5))
        n = len(report["findings"])
        filters = [tr(f"全部提示 ({n})", f"All findings ({n})")]
        filters += [f"{tr(*NOTES[key][0])} ({summary['counts'][key]})" for key in self.codes]
        self.mode = ttk.Combobox(bar, state="readonly" if n else "disabled", values=filters, width=29)
        self.mode.pack(side="left")
        self.mode.current(0)
        self.mode.bind("<<ComboboxSelected>>", self.filter)
        ttk.Label(bar, text=tr("查找项目、ID 或目录", "Find project, ID or folder")).pack(side="left", padx=8)
        self.query = tk.StringVar(w)
        self.search = ttk.Entry(bar, width=16, textvariable=self.query, exportselection=False,
                                state="normal" if n else "disabled")
        self.search.pack(side="left", fill="x", expand=True)
        self.build_table(f)
        detail = ttk.Frame(f)
        detail.grid(row=6, sticky="ew", pady=7)
        self.detail = tk.Text(detail, height=6, width=24, wrap="word", font="TkDefaultFont",
                              padx=8, pady=6, relief="flat", background="#edf4f1", exportselection=False)
        scroll = ttk.Scrollbar(detail, command=self.detail.yview)
        scroll.pack(side="right", fill="y")
        self.detail.configure(yscrollcommand=scroll.set)
        self.detail.pack(side="left", fill="x", expand=True)
        bottom = ttk.Frame(f)
        bottom.grid(row=7, sticky="ew")
        self.prev = ttk.Button(bottom, text=tr("上一页", "Previous"), command=lambda: self.render(self.page - 1))
        self.prev.pack(side="left")
        self.shown = ttk.Label(bottom)
        self.shown.pack(side="left", padx=6)
        self.next = ttk.Button(bottom, text=tr("下一页", "Next"), command=lambda: self.render(self.page + 1))
        self.next.pack(side="left")
        self.done = ttk.Button(bottom, text=tr("关闭", "Close"), command=self.close)
        self.done.pack(side="right")
        self.copy = ttk.Button(bottom, text=tr("仅复制全部统计", "Copy all counts only"), command=self.copy_counts)
        self.copy.pack(side="right", padx=6)
        self.filter()
        watch_writes(self.window, self.query, self.filter)

    def build_table(self, parent):
        frame = ttk.Frame(parent)
        frame.grid(row=5, sticky="nsew")
        tr = self.tr
        fields = (("category", tr("核对结果", "Finding"), 210), ("project", tr("项目", "Project"), 170),
                  ("id", tr("会话 ID", "Chat ID"), 295), ("other", tr("关联记录", "Related record"), 150))
        table = self.tree = ttk.Treeview(frame, columns=[k for k, _, _ in fields], show="headings",
                                         height=6, selectmode="browse")
        for key, label, width in fields:
            table.heading(key, text=label, anchor="w")
            table.column(key, width=width, minwidth=width)
        table.tag_configure("issue", foreground="#944415")
        vertical = ttk.Scrollbar(frame, command=table.yview)
        vertical.pack(side="right", fill="y")
        across = ttk.Scrollbar(frame, orient="horizontal", command=table.xview)
        across.pack(side="bottom", fill="x")
        table.configure(yscrollcommand=vertical.set, xscrollcommand=across.set)
        table.pack(side="left", fill="both", expand=True)
        table.bind("<<TreeviewSelect>>", self.describe)

    def filter(self, *args):
        mode = self.mode.current()
        code = self.codes[mode - 1] if mode > 0 else None
        term = self.query.get().strip().casefold()
        self.indices = [i for i, row in enumerate(self.report["findings"]) if matches(row, code, term)]
        self.render(0)

    def render(self, page):
        tr, n = self.tr, len(self.indices)
        self.page = max(0, min(page, (n - 1) // PAGE))
        start = self.page * PAGE
        self.tree.delete(*self.tree.get_children())
        # A chat can occur in several findings. Project findings may have no ID.
        self.visible = {}
        for i in self.indices[start:start + PAGE]:
            row = self.report["findings"][i]
            iid = f"r{i}"
            self.visible[iid] = row
            values = [tr(*NOTES[row["code"]][0])] + [
                folder_label(row[k]) or "—" for k in ("project", "id", "other")]
            urgent = row["code"] in ("lost", "project_missing", "missing", "conflict")
            self.tree.insert("", "end", iid=iid, values=values, tags=("issue",) if urgent else ())
        if self.visible:
            first = next(iter(self.visible))
            self.tree.selection_set(first)
            self.tree.focus(first)
        self.tree.yview_moveto(0)
        self.shown.configure(text=f"{start + 1}–{min(start + PAGE, n)} / {n}" if n else "0 / 0")
        self.prev.configure(state="normal" if start else "disabled")
        self.next.configure(state="normal" if n > start + PAGE else "disabled")
        self.describe()

    def describe(self, event=None):
        tr = self.tr
        selected = self.tree.selection()
        row = self.visible.get(selected[0]) if selected else None
        if row:
            message = description(row, tr)
        elif self.indices:
            message = tr("请选择一行查看建议。", "Select a finding for details.")
        elif self.report["findings"]:
            message = tr("没有匹配项。请更换筛选条件或清空搜索。", "No matches. Change the filter or clear the search.")
        elif self.report["summary"]["compared"]:
            message = tr("这次核对没有发现需跟进的记录。请在 Codex 中打开重要会话确认。",
                         "No findings for this comparison. Open important chats in Codex to check them.")
        else:
            message = tr("当前记录未发现需跟进的项目。要发现已消失的归属，请对比早期快照。也可以保存当前快照，供以后核对。",
                         "No findings in current records. Compare an earlier snapshot to identify missing memberships, or save a baseline for next time.")
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", message)
        self.detail.yview_moveto(0)
        self.detail.configure(state="disabled")

    def copy_counts(self):
        try:
            self.window.clipboard_clear()
            self.window.clipboard_append(counts_text(self.report["summary"], self.tr))
        except tk.TclError:
            self.copy.configure(text=self.tr("剪贴板不可用，重试", "Clipboard unavailable. Retry"))
        else:
            self.copy.configure(text=self.tr("已复制全部统计", "All counts copied"))

    def close(self, action=None):
        self.action = action
        self.window.destroy()

    def show(self):
        self.window.wait_visibility()
        self.window.grab_set()
        (self.tree if self.indices else self.compare).focus_set()
        self.window.wait_window()
        return self.action
