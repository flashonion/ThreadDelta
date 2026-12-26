"""Browse the two local membership inventories. The dialog has no write path."""
from collections import Counter
import tkinter as tk
from tkinter import ttk

from recovery_picker import watch_writes, fit_screen, scroll_form, single


KINDS = {
    "paired": ("两端已对应", "Paired"),
    "desktop": ("桌面端项目", "Desktop project"),
    "server": ("本地服务项目", "Local server project"),
    "unassigned": ("未归属", "Unassigned"),
    "unresolved": ("项目记录缺失或有歧义", "Project record missing or ambiguous"),
}
STATUS = {
    "both": ("两端一致", "Both stores"),
    "desktop_only": ("仅桌面端", "Desktop only"),
    "server_only": ("仅本地服务", "Server only"),
    "conflict": ("归属冲突", "Conflicting records"),
    "missing": ("缺少会话记录", "Missing chat record"),
    "unassigned": ("未归属", "Unassigned"),
    "blocked": ("无法核实", "Unsupported"),
}
FILTERS = (
    ("全部记录", "All records"), ("未归档", "Unarchived"), ("已归档", "Archived"),
    ("需核实", "Discrepancies"), ("待处理", "Pending"),
    STATUS["desktop_only"], STATUS["server_only"],
)
PAGE = 100


def folder_label(path):
    # Keep repeated spaces intact when distinguishing folders with similar names.
    return path.replace("\n", "␊").replace("\r", "␍").replace("\t", "␉")


def project_name(number, project, tr):
    group = tr(*KINDS[project["kind"]])
    name = single(project["name"]) if project["kind"] not in ("unassigned", "unresolved") else ""
    root = folder_label(project["roots"][0]) if project["roots"] else ""
    label = "    ·    ".join(part for part in (name, root, group) if part)
    return f"{number}. {label}    ({len(project['rows'])})"


def discrepancy(row):
    return row["status"] not in ("both", "unassigned")


def matches(row, mode, query, titles):
    if not (True, row["archived"] is False, row["archived"] is True, discrepancy(row),
            row["pending"], row["status"] == "desktop_only", row["status"] == "server_only")[mode]:
        return False
    return (not query or query in row["id"].casefold() or query in row["cwd"].casefold()
            or (titles and query in row["title"].casefold()))


def overview(report, tr):
    d, s, p, n = (report[k] for k in ("desktop", "server", "paired", "pending"))
    return tr(f"桌面端项目 {d}   ·   本地服务项目 {s}   ·   已对应 {p}   ·   待处理会话 {n}",
              f"Desktop projects {d}   ·   Server projects {s}   ·   Paired {p}   ·   Pending chats {n}")


def totals(rows, tr):
    n, pending = len(rows), sum(r["pending"] for r in rows)
    archive = Counter(r["archived"] for r in rows)
    counts = Counter(r["status"] for r in rows)
    lines = [
        tr(f"记录 {n} 条   ·   未归档 {archive[False]}   ·   已归档 {archive[True]}   ·   归档状态未知 {archive[None]}   ·   待处理 {pending}",
           f"Records {n}   ·   Unarchived {archive[False]}   ·   Archived {archive[True]}   ·   Archive unknown {archive[None]}   ·   Pending {pending}"),
        "   ·   ".join(f"{tr(*STATUS[k])} {counts[k]}" for k in ("both", "desktop_only", "server_only")),
    ]
    extra = [f"{tr(*v)} {counts[k]}" for k, v in STATUS.items()
             if k not in ("both", "desktop_only", "server_only") and counts[k]]
    if extra:
        lines.append("   ·   ".join(extra))
    return "\n".join(lines)


class MembersDialog:
    def __init__(self, parent, tr, home, report):
        self.tr, self.report = tr, report
        self.current = None
        self.items = []
        w = self.window = tk.Toplevel(parent)
        w.title("ThreadDelta · " + tr("只读浏览项目会话", "Browse project chats (read-only)"))
        w.transient(parent)
        w.protocol("WM_DELETE_WINDOW", self.close)
        w.bind("<Escape>", lambda e: self.close())
        fit_screen(w, 950, 730)
        _, f = scroll_form(w, (18, 12))
        f.columnconfigure(0, weight=1)
        f.rowconfigure(6, weight=1)
        ttk.Label(f, text=overview(report, tr), foreground="#086655", font=("TkDefaultFont", 11, "bold"),
                  wraplength=780).grid(row=0, sticky="w")
        note = tr("仅显示本机记录。侧栏分区、置顶、云端同步和移除项目时的计数需在应用内确认。",
                  "Local records only. Check sidebar sections, pins, cloud sync and removal counts in Codex.")
        if report.get("migrationIncomplete"):
            note += tr("\n本机记录显示会话归属迁移尚未完成，具体原因未知。",
                       "\nThis host reports incomplete chat assignment migration. The cause is unknown.")
        ttk.Label(f, text=note, wraplength=785).grid(row=1, sticky="w", pady=(2, 8))
        names = [project_name(i, p, tr) for i, p in enumerate(report["projects"], 1)]
        self.projects = ttk.Combobox(f, state="readonly", values=names)
        self.projects.set(tr("选择项目，核对同名项目的文件夹", "Choose a project and check the folder for matching names")
                          if names else tr("未找到本地项目", "No local projects found"))
        self.projects.grid(row=2, sticky="ew")
        self.projects.bind("<<ComboboxSelected>>", self.change)
        self.roots = tk.StringVar(w)
        ttk.Entry(f, state="readonly", textvariable=self.roots, exportselection=False).grid(row=3, sticky="ew", pady=4)
        self.counts = ttk.Label(f, wraplength=795)
        self.counts.grid(row=4, sticky="w", pady=(2, 4))
        bar = ttk.Frame(f)
        bar.grid(row=5, sticky="ew", pady=(0, 5))
        self.mode = ttk.Combobox(bar, state="readonly", values=[tr(*label) for label in FILTERS], width=16)
        self.mode.pack(side="left")
        self.mode.bind("<<ComboboxSelected>>", self.filter)
        prompt = (tr("查找 ID、工作目录或标题", "Find ID, folder or title") if report["titles"]
                  else tr("查找 ID 或工作目录", "Find ID or folder"))
        ttk.Label(bar, text=prompt).pack(side="left", padx=8)
        self.query = tk.StringVar(w)
        self.search = ttk.Entry(bar, width=16, textvariable=self.query, exportselection=False)
        self.search.pack(side="left", fill="x", expand=True)
        self.build_table(f)
        detail = ttk.Frame(f)
        detail.grid(row=7, sticky="ew", pady=5)
        self.detail = tk.Text(detail, height=3, width=24, wrap="word", font="TkDefaultFont",
                              relief="flat", background="#edf4f1", exportselection=False)
        scroll = ttk.Scrollbar(detail, command=self.detail.yview)
        scroll.pack(side="right", fill="y")
        self.detail.configure(yscrollcommand=scroll.set)
        self.detail.pack(side="left", fill="x", expand=True)
        bottom = ttk.Frame(f)
        bottom.grid(row=8, sticky="ew")
        self.prev = ttk.Button(bottom, text=tr("上一页", "Previous"), command=lambda: self.render(self.page - 1))
        self.prev.pack(side="left")
        self.shown = ttk.Label(bottom)
        self.shown.pack(side="left", padx=6)
        self.next = ttk.Button(bottom, text=tr("下一页", "Next"), command=lambda: self.render(self.page + 1))
        self.next.pack(side="left")
        ttk.Button(bottom, text=tr("关闭", "Close"), command=self.close).pack(side="right")
        self.copy = ttk.Button(bottom, command=self.copy_counts)
        self.copy.pack(side="right", padx=6)
        self.change()
        watch_writes(self.window, self.query, self.filter)

    def build_table(self, parent):
        frame = ttk.Frame(parent)
        frame.grid(row=6, sticky="nsew")
        tr = self.tr
        fields = [("id", tr("会话 ID", "Chat ID"), 315), ("status", tr("归属", "Membership"), 150),
                  ("archive", tr("归档状态", "Archive"), 88), ("pending", tr("待处理", "Pending"), 75)]
        if self.report["titles"]:
            fields.append(("title", tr("标题", "Title"), 145))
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

    def change(self, event=None):
        i = self.projects.current()
        self.current = p = self.report["projects"][i] if i >= 0 else None
        self.roots.set("    ·    ".join(folder_label(v) for v in p["roots"]) if p else "")
        self.counts.configure(text=totals(p["rows"], self.tr) if p else "")
        self.copy.configure(state="normal" if p else "disabled",
                            text=self.tr("仅复制整组统计", "Copy group counts only"))
        self.mode.configure(state="readonly" if p else "disabled")
        self.search.configure(state="normal" if p else "disabled")
        self.mode.current(0)
        if self.query.get():
            self.query.set("")
        else:
            self.filter()

    def filter(self, *args):
        mode, term = self.mode.current(), self.query.get().strip().casefold()
        rows = self.current["rows"] if self.current else []
        self.items = [r for r in rows if matches(r, mode, term, self.report["titles"])]
        self.render(0)

    def render(self, page):
        tr = self.tr
        n = len(self.items)
        self.page = max(0, min(page, (n - 1) // PAGE))
        start = self.page * PAGE
        self.tree.delete(*self.tree.get_children())
        self.visible = {}
        state = {True: tr("已归档", "Archived"), False: tr("未归档", "Unarchived"), None: tr("未知", "Unknown")}
        for row in self.items[start:start + PAGE]:
            key = row["id"]
            self.visible[key] = row
            values = [key, tr(*STATUS[row["status"]]), state[row["archived"]], tr("是", "Yes") if row["pending"] else "—"]
            if self.report["titles"]:
                values.append(single(row["title"]))
            self.tree.insert("", "end", iid=key, values=values,
                             tags=("issue",) if discrepancy(row) or row["pending"] else ())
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
            lines = [tr("会话 ID   ", "Chat ID   ") + row["id"],
                     tr("工作目录   ", "Working directory   ") + (row["cwd"] or tr("未知", "Unknown"))]
            if self.report["titles"]:
                lines.append(tr("标题   ", "Title   ") + (single(row["title"]) or "—"))
            text = "\n".join(lines)
        elif self.items:
            text = tr("选择一行查看完整的会话 ID 和工作目录。", "Select a row to see the full chat ID and working directory.")
        elif not self.current:
            text = tr("请先选择一个项目。", "Choose a project first.")
        elif not self.current["rows"]:
            text = tr("这组本地记录中没有会话。", "This group contains no local chat records.")
        else:
            text = tr("没有匹配的会话。请更换筛选条件。", "No matching chats. Try another filter.")
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", text)
        self.detail.configure(state="disabled")

    def copy_counts(self):
        if not self.current:
            return
        try:
            self.window.clipboard_clear()
            self.window.clipboard_append(totals(self.current["rows"], self.tr))
        except tk.TclError:
            self.copy.configure(text=self.tr("剪贴板不可用，重试", "Clipboard unavailable. Retry"))
        else:
            self.copy.configure(text=self.tr("整组统计已复制", "Group counts copied"))

    def close(self):
        self.window.destroy()

    def show(self):
        self.window.wait_visibility()
        self.window.grab_set()
        self.projects.focus_set()
        self.window.wait_window()
