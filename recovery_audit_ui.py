"""Compare a private list of original chat IDs with a local project, read-only."""
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import ttk

import recovery_audit
from recovery_picker import watch_writes, error_text, fit_screen, scroll_form, single
from recovery_store import RecoveryError


STATUS = {
    "verified": ("归属一致", "Membership verified"),
    "detached": ("尚未归属", "Unassigned"),
    "missing": ("找不到会话记录", "Chat record missing"),
    "wrong_project": ("属于其他项目", "Assigned elsewhere"),
    "conflict": ("归属记录冲突", "Conflicting records"),
    "unavailable": ("聊天文件无法核实", "Cannot verify transcript file"),
    "blocked": ("此会话暂不支持核对", "Unsupported chat or pending update"),
}


def summary(result, tr):
    n, total, extras = result["counts"].get("verified", 0), result["total"], result["extras"]
    text = tr(f"归属一致 {n} / {total} 条   ·   清单外另有关联 {extras} 条",
              f"Membership verified for {n} / {total}   ·   {extras} other IDs linked outside the list")
    if not result["fileCheck"]:
        text += tr("\n数据库没有聊天文件路径，请另行确认原文件。", "\nNo transcript paths available. Check the files separately.")
    return text


def counts_text(result, tr):
    """Only include known fields, even if the report later gains more metadata."""
    lines = [summary(result, tr)]
    for key, label in STATUS.items():
        if key != "verified":
            lines.append(f"{tr(*label)}  {result['counts'].get(key, 0)}")
    return "\n".join(lines)


def explain(exc, tr):
    if not isinstance(exc, RecoveryError):
        return tr("核对失败，请完全退出 Codex 并检查数据目录。", "Check failed. Quit Codex and check the selected profile.")
    if str(exc) == "Select a checklist containing 1 to 10,000 reviewed chats.":
        return tr("请输入 1 至 10,000 个会话 ID，每行一个。", "Enter 1 to 10,000 chat IDs, one per line.")
    if str(exc) == "The selected project changed. Reload the project list and try again.":
        return tr("所选项目已变化。请关闭此窗口，重新打开核对并选择项目。", str(exc))
    return error_text(tr, exc)


class AuditDialog:
    def __init__(self, parent, tr, home, targets):
        self.tr, self.home, self.targets = tr, home, targets
        self.busy, self.result = False, None
        self.pool = ThreadPoolExecutor(max_workers=1)
        w = self.window = tk.Toplevel(parent)
        w.title("ThreadDelta · " + tr("只读核对项目归属", "Check project memberships (read-only)"))
        w.transient(parent)
        w.protocol("WM_DELETE_WINDOW", self.close)
        w.bind("<Escape>", lambda e: self.close())
        fit_screen(w, 830, 630)
        _, f = scroll_form(w, (18, 15))
        f.columnconfigure(0, weight=1)
        f.rowconfigure(7, weight=1)
        ttk.Label(f, text=tr("选择要核对的本地项目", "Choose the local project to check"),
                  foreground="#086655", font=("TkDefaultFont", 13, "bold")).grid(row=0, sticky="w", pady=(0, 5))
        names = [f"{i}. {single(c['name'])}    ·    {single(c['target'])}" for i, c in enumerate(targets, 1)]
        self.projects = ttk.Combobox(f, state="readonly", values=names)
        self.projects.set(tr("请选择项目", "Choose a project"))
        self.projects.grid(row=1, sticky="ew")
        self.projects.bind("<<ComboboxSelected>>", self.change)
        self.roots = tk.StringVar(w)
        ttk.Entry(f, state="readonly", textvariable=self.roots).grid(row=2, sticky="ew", pady=(4, 8))
        ttk.Label(f, text=tr("粘贴原始会话 ID，每行一个。仅在本机核对，项目和会话均不会更改。",
                             "Paste the original chat IDs, one per line. This local check leaves all chats and projects unchanged."),
                  wraplength=660).grid(row=3, sticky="w")
        box = ttk.Frame(f)
        box.grid(row=4, sticky="ew", pady=6)
        self.paste = tk.Text(box, font="TkFixedFont", width=42, height=5, padx=6, pady=4, exportselection=False)
        scroll = ttk.Scrollbar(box, command=self.paste.yview)
        scroll.pack(side="right", fill="y")
        self.paste.configure(yscrollcommand=scroll.set)
        self.paste.pack(side="left", fill="x", expand=True)
        self.paste.bind("<<Modified>>", self.modified)
        self.paste.bind("<Tab>", self.next_control)
        bar = ttk.Frame(f)
        bar.grid(row=5, sticky="ew")
        self.run = ttk.Button(bar, text=tr("只读核对", "Check IDs"), command=self.start, style="Go.TButton")
        self.run.pack(side="left")
        self.info = ttk.Label(bar, wraplength=470)
        self.info.pack(side="left", padx=10)
        filters = ttk.Frame(f)
        filters.grid(row=6, sticky="ew", pady=8)
        ttk.Label(filters, text=tr("查找 ID", "Find ID")).pack(side="left")
        self.query = tk.StringVar(w)
        self.issues_only = tk.BooleanVar(w)
        ttk.Entry(filters, textvariable=self.query, width=18, exportselection=False).pack(
            side="left", fill="x", expand=True, padx=6)
        ttk.Checkbutton(filters, text=tr("仅看未通过项", "Exceptions only"), variable=self.issues_only).pack(side="left")
        self.shown = ttk.Label(filters)
        self.shown.pack(side="left", padx=6)
        self.build_table(f)
        bottom = ttk.Frame(f)
        bottom.grid(row=8, sticky="ew", pady=(8, 0))
        self.copy = ttk.Button(bottom, command=self.copy_counts)
        self.copy.pack(side="left")
        self.done = ttk.Button(bottom, text=tr("关闭", "Close"), command=self.close)
        self.done.pack(side="right")
        watch_writes(self.window, self.query, self.filter)
        watch_writes(self.window, self.issues_only, self.filter)
        self.change()

    def build_table(self, parent):
        frame = ttk.Frame(parent)
        frame.grid(row=7, sticky="nsew")
        table = self.tree = ttk.Treeview(frame, columns=("id", "status"), show="headings", height=6, selectmode="browse")
        table.heading("id", text=self.tr("会话 ID", "Chat ID"), anchor="w")
        table.heading("status", text=self.tr("核对结果", "Result"), anchor="w")
        table.column("id", width=340, minwidth=275)
        table.column("status", width=245, minwidth=220)
        table.tag_configure("issue", foreground="#944415")
        scroll = ttk.Scrollbar(frame, command=table.yview)
        scroll.pack(side="right", fill="y")
        across = ttk.Scrollbar(frame, orient="horizontal", command=table.xview)
        across.pack(side="bottom", fill="x")
        table.configure(yscrollcommand=scroll.set, xscrollcommand=across.set)
        table.pack(side="left", fill="both", expand=True)

    def next_control(self, event):
        self.paste.tk_focusNext().focus_set()
        return "break"

    def change(self, event=None):
        index = self.projects.current()
        roots = self.targets[index]["roots"] if index >= 0 else []
        self.roots.set("   ·   ".join(single(p) for p in roots))
        self.reset()

    def modified(self, event):
        if self.paste.edit_modified():
            self.paste.edit_modified(False)
            if not self.busy:
                self.reset()

    def reset(self):
        self.result = None
        self.info.configure(text="")
        self.filter()
        self.copy.configure(state="disabled", text=self.tr("仅复制统计数字", "Copy counts only"))
        self.controls()

    def controls(self):
        ready = not self.busy and self.projects.current() >= 0 and self.paste.get("1.0", "end-1c").strip()
        self.run.configure(state="normal" if ready else "disabled")
        self.projects.configure(state="disabled" if self.busy else "readonly")
        self.paste.configure(state="disabled" if self.busy else "normal")
        self.done.configure(state="disabled" if self.busy else "normal")

    def start(self):
        i = self.projects.current()
        text = self.paste.get("1.0", "end-1c")
        if self.busy or i < 0 or not text.strip():
            return
        choice = self.targets[i]
        self.busy = True
        self.reset()
        self.info.configure(text=self.tr("正在本机核对…", "Checking locally…"), foreground="#086655")
        try:
            future = self.pool.submit(recovery_audit.check, self.home, choice["target"], choice["server"],
                                      list(choice["roots"]), text)
        except Exception as exc:
            self.failed(exc)
            return
        self.window.after(60, self.poll, future)

    def failed(self, exc):
        self.busy = False
        self.controls()
        self.info.configure(text=explain(exc, self.tr), foreground="#944415")

    def poll(self, future):
        if not future.done():
            self.window.after(60, self.poll, future)
            return
        try:
            result = future.result()
        except Exception as exc:
            self.failed(exc)
            return
        self.busy = False
        self.controls()
        issues = result["counts"].get("verified", 0) != result["total"]
        self.query.set("")
        self.result = result
        self.issues_only.set(issues)
        self.info.configure(text=summary(result, self.tr),
                            foreground="#944415" if issues or not result["fileCheck"] else "#086655")
        self.copy.configure(state="normal")

    def filter(self, *args):
        self.tree.delete(*self.tree.get_children())
        if not self.result:
            self.shown.configure(text="")
            return
        query, issues = self.query.get().strip().casefold(), self.issues_only.get()
        n = 0
        for row in self.result["rows"]:
            key, status = row["id"], row["status"]
            if (issues and status == "verified") or query not in key.casefold():
                continue
            self.tree.insert("", "end", iid=key, values=(key, self.tr(*STATUS[status])),
                             tags=() if status == "verified" else ("issue",))
            n += 1
        self.shown.configure(text=self.tr(f"显示 {n} 条", f"{n} shown"))

    def copy_counts(self):
        if self.result:
            try:
                self.window.clipboard_clear()
                self.window.clipboard_append(counts_text(self.result, self.tr))
            except tk.TclError:
                self.copy.configure(text=self.tr("剪贴板不可用，重试", "Clipboard unavailable. Retry"))
            else:
                self.copy.configure(text=self.tr("已复制统计数字", "Counts copied"))

    def close(self):
        if not self.busy:
            self.pool.shutdown(wait=False)
            self.window.destroy()

    def show(self):
        self.window.wait_visibility()
        self.window.grab_set()
        self.projects.focus_set()
        self.window.wait_window()
