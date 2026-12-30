"""Review local evidence and build a private selection in memory."""
import tkinter as tk
from tkinter import ttk, messagebox

import recovery_review as review
from recovery_store import RecoveryError


def single(text):
    return " ".join(str(text).split())


def watch_writes(window, variable, callback):
    """Remove the Tcl callback, and its reference to the dialog, on every exit."""
    token = variable.trace_add("write", callback)

    def detach(event):
        # A toplevel also receives destroy events from all its children.
        if event.widget is window:
            variable.trace_remove("write", token)

    window.bind("<Destroy>", detach, add="+")


def fit_screen(window, width, height):
    """Allow for the taskbar and title bar on short laptop screens."""
    scale = max(1, window.winfo_fpixels("1i") / 96)
    x = max(320, window.winfo_screenwidth() - 40)
    y = max(280, window.winfo_screenheight() - 100)
    window.minsize(min(x, 620), min(y, 440))
    window.geometry(f"{min(x, round(width * scale))}x{min(y, round(height * scale))}")


def scroll_form(parent, padding, tk=tk, ttk=ttk):
    """Leave all controls reachable even if the OS scales text beyond the screen."""
    shell = ttk.Frame(parent)
    shell.pack(fill="both", expand=True)
    shell.columnconfigure(0, weight=1)
    shell.rowconfigure(0, weight=1)
    canvas = tk.Canvas(shell, width=1, height=1, borderwidth=0, highlightthickness=0, takefocus=False)
    canvas.grid(row=0, column=0, sticky="nsew")
    horiz = ttk.Scrollbar(shell, orient="horizontal", command=canvas.xview)
    vert = ttk.Scrollbar(shell, orient="vertical", command=canvas.yview)
    canvas.configure(xscrollcommand=horiz.set, yscrollcommand=vert.set)
    body = ttk.Frame(canvas, padding=padding)
    item = canvas.create_window(0, 0, anchor="nw", window=body)

    def fit(event=None):
        width, height = shell.winfo_width(), shell.winfo_height()
        if min(width, height) <= 1:
            return
        x, y = body.winfo_reqwidth(), body.winfo_reqheight()
        # A scrollbar can force the other one to become necessary.
        v, h = vert.winfo_reqwidth(), horiz.winfo_reqheight()
        show_x = x > width - (v if y > height else 0)
        show_y = y > height - (h if show_x else 0)
        if show_x:
            horiz.grid(row=1, column=0, sticky="ew")
        else:
            horiz.grid_remove()
        if show_y:
            vert.grid(row=0, column=1, sticky="ns")
        else:
            vert.grid_remove()
        x, y = max(x, width - v * show_y), max(y, height - h * show_x)
        canvas.itemconfigure(item, width=x, height=y)
        canvas.configure(scrollregion=(0, 0, x, y))

    def reveal(event):
        widget = event.widget
        # Tcl can send events for a combobox pop-down without a Python widget.
        if not isinstance(widget, tk.Misc) or not str(widget).startswith(str(body) + "."):
            return
        for start, size, limit, offset, extent, move in (
            (widget.winfo_rootx() - body.winfo_rootx(), widget.winfo_width(),
             canvas.winfo_width(), canvas.canvasx(0), body.winfo_width(), canvas.xview_moveto),
            (widget.winfo_rooty() - body.winfo_rooty(), widget.winfo_height(),
             canvas.winfo_height(), canvas.canvasy(0), body.winfo_height(), canvas.yview_moveto),
        ):
            if start < offset or size >= limit:
                move(max(0, start) / extent)
            elif start + size > offset + limit:
                move((start + size - limit) / extent)

    shell.bind("<Configure>", fit)
    body.bind("<Configure>", fit)
    # The toplevel outlives the form when switching pages or languages.
    binding = parent.bind("<FocusIn>", reveal, add="+")
    shell.bind("<Destroy>", lambda e: parent.unbind("<FocusIn>", binding))
    return shell, body


def error_text(tr, exc):
    message = str(exc)
    if message.startswith("Found a non-empty WAL or rollback journal."):
        return tr("检测到尚未合并的数据库日志。请完全关闭 Codex 后重试，保留数据库及其日志文件。", message)
    translations = {
        "Save the baseline in a separate local folder outside the Codex profile.":
            "请在 Codex 数据目录外另选一个本机文件夹存放私人快照。",
        "Select an earlier project snapshot.": "请选择早期项目快照。",
        "Mixed account identities in the historical snapshot.": "早期快照包含多个账号，无法确认原归属。",
        "Ambiguous historical project mapping. Try an earlier backup.": "旧项目对应关系有歧义，请使用其他快照。",
        "Earlier Desktop and server folders disagree.": "早期快照中两端的项目目录不一致。",
        "Expected Desktop settings database version 1. Use read-only checks on other versions.":
            "仅支持桌面端设置数据库第 1 版。请使用只读检查。",
        "Missing .codex-global-state.sqlite. Select your Desktop profile.":
            "没有找到 .codex-global-state.sqlite，请选择桌面版 Codex 使用的数据目录。",
        "Missing state_5.sqlite. Both databases must be together.":
            "没有找到 state_5.sqlite。两份数据库需要位于同一目录。",
        "Select a local Codex home without linked directories.": "请选择不含目录链接的本机 Codex 数据目录。",
        "Database check failed. Use an independent backup.": "数据库检查失败。请先核对独立备份。",
        "The selected database schema is unsupported.": "当前数据库结构不受支持，请使用只读检查。",
        "Mixed account identities detected. Use a single-account profile.":
            "检测到多个账号，请选择仅含一个账号的数据目录。",
        "Desktop catalog, ID mapping or unassigned markers unavailable. Create a local target first.":
            "缺少桌面端项目列表、ID 映射或未归属标记。请先核对数据目录并在 Codex 内创建本地项目。",
        "Multiple threads point to the same transcript. Check the original files before continuing.":
            "多条记录指向同一份聊天文件。请核对原始文件后再继续。",
        "Transcript files changed. Review the original files again.":
            "聊天文件已变化，请重新核对原件。",
        "A transcript is missing, empty, linked or outside the selected profile, or its name does not match the thread ID. Check the original files.":
            "部分聊天文件缺失、为空、通过链接访问、位于其他目录或文件名与会话 ID 不符。请核对原件。",
        "No recovery folder found in this profile.": "当前目录中还没有恢复记录。请核对 Codex 数据目录。",
        "No recovery batch found in this profile.": "当前目录中没有可复核的批次。",
        "File already exists. Choose a new filename.": "文件已存在，请换一个新文件名。",
        "Unexpected or duplicate thread ID.": "会话 ID 格式有误或重复，请每行只粘贴一个 ID。",
        "Select at least one historical member whose working directory matches the original project.":
            "请至少勾选一条工作目录位于原项目内的旧归属。仅凭目录线索无法重建项目。",
        "Database is in use or unavailable. Quit all Codex clients and try again.":
            "数据库正在使用或无法访问。请完全退出 Codex、命令行和编辑器插件后重试。",
        "Create an unlinked local project in Desktop for the original folders, then quit Codex.":
            "找不到符合条件的本地项目。若原项目已消失，请尝试「重建消失的项目」。",
        "Create a local project for the same folders in the same order, then quit Codex.":
            "找不到目录及顺序匹配的项目。请核对旧记录，若项目已消失请选择「重建消失的项目」。",
        "No original projects in this snapshot. Choose a backup from before the loss.":
            "记录中没有原项目，请选择故障前的备份。",
        "No missing project with documented local members in this backup.":
            "这份备份中没有可重建的项目。请使用包含原会话归属的早期记录。",
        "The earlier project is still registered in Desktop.": "原项目仍在桌面端登记，请试用「从旧记录找回」。",
        "The original directory is already registered. Use Find from backup for the existing project.":
            "原目录已有项目，请选择「从旧记录找回」。",
        "An original project directory is missing or inaccessible.": "原项目目录不存在或无法访问，请核对文件夹。",
        "Preview expired. Review this batch again.": "预览已失效，请刷新预览并重新核对。",
        "Expected ordinary, separate SQLite or checklist files. Check the selected directory.":
            "请核对数据目录是否包含两份独立的数据库文件，并确认选中的清单可读取。",
        "Unsupported or inconsistent Codex records. No automatic repair is available.":
            "记录不受支持或存在冲突，无法自动恢复。请先用只读工具核对。",
    }
    return tr(translations.get(message, message), message)


class Picker:
    """A second project selection always starts from an empty set."""
    def __init__(self, parent, tr, choices, inventory=False):
        self.tr, self.choices, self.inventory = tr, choices, inventory
        self.folder_review = bool(choices and all(c.get("folderReview") for c in choices))
        self.selected, self.visible, self.result = set(), [], None
        w = self.window = tk.Toplevel(parent)
        w.title("ThreadDelta · " + tr("核对会话", "Review chats"))
        w.transient(parent)
        fit_screen(w, 870, 610)
        w.bind("<Escape>", lambda e: w.destroy())
        _, f = scroll_form(w, (18, 15))
        f.columnconfigure(0, weight=1)
        f.rowconfigure(5, weight=1)
        caption = tr("选择目标项目", "Choose a destination") if inventory or self.folder_review else tr(
            "原项目  →  目标项目", "Earlier project  →  Destination")
        if choices and all(c.get("rebuild") for c in choices):
            caption = tr("重建消失的项目（实验性）", "Rebuild missing project (experimental)")
        ttk.Label(f, text=caption, foreground="#086655", font=("TkDefaultFont", 13, "bold")).grid(
            row=0, sticky="w", pady=(0, 5))
        def name(i, c):
            old = "" if inventory or self.folder_review else single(c["original"]["name"]) + "  →  "
            if c.get("rebuild"):
                old += tr("新建本地项目 ", "New local project ")
            return f"{i + 1}. {old}{single(c['name'])}    ·    {single(c['target'])}"
        self.projects = ttk.Combobox(f, state="readonly", values=[name(i, c) for i, c in enumerate(choices)])
        self.projects.grid(row=1, sticky="ew")
        self.projects.bind("<<ComboboxSelected>>", self.change)
        paths = ttk.Frame(f)
        paths.grid(row=2, sticky="ew", pady=5)
        self.roots = tk.Text(paths, height=2, width=20, wrap="char", font="TkDefaultFont",
                             relief="flat", padx=5, pady=2, takefocus=False)
        scroll = ttk.Scrollbar(paths, command=self.roots.yview)
        self.roots.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.roots.pack(side="left", fill="x", expand=True)
        self.info = ttk.Label(f, foreground="#944415", wraplength=625)
        self.info.grid(row=3, sticky="ew", pady=(0, 7))
        if inventory:
            box = ttk.Frame(f)
            box.grid(row=5, sticky="nsew")
            self.paste = tk.Text(box, width=45, height=6, wrap="char", font="TkFixedFont", padx=8, pady=8)
            scroll = ttk.Scrollbar(box, command=self.paste.yview)
            scroll.pack(side="right", fill="y")
            self.paste.configure(yscrollcommand=scroll.set)
            self.paste.pack(side="left", fill="both", expand=True)
            self.paste.bind("<Tab>", self.leave_paste)
            self.paste.bind("<<Modified>>", self.modified)
        else:
            self.build_list(f)
        details = ttk.Frame(f)
        details.grid(row=6, sticky="ew", pady=6)
        self.detail = tk.Text(details, height=3, width=20, wrap="word", font="TkDefaultFont", background="#edf4f1",
                              foreground="#183632", relief="flat", state="disabled", padx=8, pady=5)
        scroll = ttk.Scrollbar(details, command=self.detail.yview)
        scroll.pack(side="right", fill="y")
        self.detail.configure(yscrollcommand=scroll.set, takefocus=False)
        self.detail.pack(side="left", fill="x", expand=True)
        bar = ttk.Frame(f)
        bar.grid(row=7, sticky="ew")
        self.count = ttk.Label(bar, foreground="#086655")
        self.count.pack(side="left")
        self.preview = ttk.Button(bar, text=tr("核对并预览", "Review selection"), style="Go.TButton",
                                  command=self.finish)
        self.preview.pack(side="right")
        ttk.Button(bar, text=tr("取消", "Cancel"), command=w.destroy).pack(side="right", padx=8)
        if len(choices) == 1:
            self.projects.current(0)
        else:
            self.projects.set(tr("请选择对应项目", "Choose a project"))
        self.change()

    def leave_paste(self, event):
        self.paste.tk_focusNext().focus_set()
        return "break"

    def build_list(self, f):
        tr = self.tr
        tools = ttk.Frame(f)
        tools.grid(row=4, sticky="ew", pady=(0, 8))
        ttk.Label(tools, text=tr("搜索", "Find")).pack(side="left")
        self.query = tk.StringVar(self.window)
        watch_writes(self.window, self.query, self.filter)
        self.search = ttk.Entry(tools, textvariable=self.query, width=14)
        self.search.pack(side="left", fill="x", expand=True, padx=6)
        self.search.bind("<Down>", self.first_result)
        self.window.bind("<Control-f>", self.focus_search)
        self.priors = ttk.Button(tools, text=tr("勾选全部旧归属", "Select all previous"), command=self.previous)
        if not self.folder_review:
            self.priors.pack(side="left", padx=4)
        else:
            self.active_only = tk.BooleanVar(self.window, value=False)
            ttk.Checkbutton(tools, variable=self.active_only, command=self.filter,
                            text=tr("仅显示未归档", "Unarchived only")).pack(side="left", padx=4)
        ttk.Button(tools, text=tr("清空勾选", "Clear"), command=self.clear).pack(side="left")
        frame = ttk.Frame(f)
        frame.grid(row=5, sticky="nsew")
        columns = ("tick", "source", "id", "place")
        t = self.tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse", height=6)
        for col, text, width in zip(columns, [tr("选", "Pick"), tr("依据", "Evidence"),
                                              tr("标题或 ID", "Title or ID"), tr("工作目录", "Working folder")],
                                     (55, 108, 275, 175)):
            t.heading(col, text=text, anchor="w")
            t.column(col, width=width, minwidth=42, stretch=col in ("id", "place"))
        t.tag_configure("hint", foreground="#944415")
        t.tag_configure("picked", background="#def0e8", foreground="#086655")
        scroll = ttk.Scrollbar(frame, command=t.yview)
        scroll.pack(side="right", fill="y")
        t.configure(yscrollcommand=scroll.set)
        t.pack(side="left", fill="both", expand=True)
        t.bind("<ButtonRelease-1>", self.clicked)
        t.bind("<space>", lambda event: self.toggle(t.focus()))
        t.bind("<<TreeviewSelect>>", self.describe)

    @property
    def choice(self):
        idx = self.projects.current()
        return self.choices[idx] if idx >= 0 else None

    def change(self, event=None):
        tr, c = self.tr, self.choice
        self.selected.clear()
        self.roots.configure(state="normal")
        self.roots.delete("1.0", "end")
        if c:
            self.roots.insert("1.0", "\n".join(single(p) for p in c["roots"]))
        self.roots.configure(state="disabled")
        if self.inventory:
            self.paste.configure(state="normal")
            self.paste.delete("1.0", "end")
            self.paste.configure(state="normal" if c else "disabled")
            self.info.configure(text=tr("每行粘贴一个已独立核实的 ID。切换项目会清空输入。",
                                        "Paste one verified ID per line. Switching projects clears the list."))
            self.describe()
            self.stats()
            return
        self.entries = {e["id"]: e for e in c["entries"]} if c else {}
        n = sum(e["evidence"] == "prior" for e in self.entries.values())
        h = len(self.entries) - n
        if c:
            k, m, b = c["kept"], c["missing"], c["blocked"]
            stats = tr(f"旧归属 {n}   ·   目录线索 {h}   ·   已在目标中 {k}   ·   缺失 {m}   ·   排除 {b}",
                       f"Previous {n}    ·    Folder hints {h}    ·    Already assigned {k}    ·    Missing {m}    ·    Blocked {b}")
            if self.folder_review:
                a = sum(e["archived"] for e in self.entries.values())
                stats = tr(f"目录线索 {h} 条（其中 {a} 条已归档，无旧归属记录）。目录相同不能证明原归属；只勾选你能独立确认的会话。",
                           f"{h} folder clues ({a} archived; no earlier membership record). A matching folder is not proof. Select only chats you can independently confirm.")
                if not c.get("fileCheck"):
                    stats += "\n" + tr("此版本无聊天文件路径，请自行确认原件存在。",
                                       "This schema has no transcript paths; confirm the original files separately.")
            if c.get("rebuild"):
                stats = tr("请至少勾选一条工作目录位于原项目内的旧归属。确认后才会创建无云端关联的新项目。",
                           "Include a previous member in the original folder. Only confirmation creates a new local project without a cloud link.") + "\n" + stats
        else:
            stats = ""
        self.info.configure(text=stats)
        self.query.set("")

    def describe(self, event=None):
        tr = self.tr
        if self.inventory:
            note = tr("会逐条检查当前归属。缺失、冲突或重复的 ID 会阻止本次恢复。",
                      "Missing, conflicting or duplicate IDs will stop the batch.")
        else:
            item = self.entries.get(self.tree.focus())
            note = tr("点第一列或按空格勾选。目录相同只是一条线索，请逐条核实。可按 ID、标题或路径搜索。",
                      "Click the first column or press Space. Check each folder hint individually. Search by ID, title or path.")
            if not self.choice:
                note = tr("请先从上方列表选择项目。", "Choose a project above to see its chats.")
            elif not self.entries:
                if self.folder_review:
                    note = tr("没有符合条件的目录线索。可选择其他项目，或从旧记录核对。",
                              "No eligible folder clues. Choose another project or review an earlier record.")
                else:
                    note = tr("没有可恢复的会话。请核对上方的已归属、缺失和排除数量，或选择其他项目。",
                              "No chats to restore. Check the assigned, missing and blocked counts above or choose another project.")
            elif not self.visible:
                if self.folder_review:
                    note = tr("未找到匹配的会话。请清空搜索或调整归档筛选。",
                              "No matches. Clear the search or change the archive filter.")
                else:
                    note = tr("未找到匹配的会话。请清空搜索或换个关键词。", "No matches. Clear the search or try another term.")
            elif item:
                archive = tr("已归档", "Archived") if item["archived"] else ""
                note = f"{item['id']}   {archive}\n{single(item['cwd'])}\n{single(item['title'])}"
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", note)
        self.detail.yview_moveto(0)
        self.detail.configure(state="disabled")

    def focus_search(self, event):
        self.search.focus_set()
        self.search.selection_range(0, "end")
        return "break"

    def first_result(self, event):
        if self.visible:
            key = self.visible[0]
            self.tree.focus_set()
            self.tree.focus(key)
            self.tree.selection_set(key)
            self.tree.see(key)
        return "break"

    def filter(self, *args):
        q = self.query.get().casefold().strip()
        active_only = self.folder_review and self.active_only.get()
        self.tree.delete(*self.tree.get_children())
        self.visible = [e["id"] for e in self.entries.values()
                        if (not active_only or not e["archived"]) and
                        (not q or any(q in e[k].casefold() for k in ("id", "title", "cwd")))]
        for key in self.visible:
            self.tree.insert("", "end", iid=key, **self.row(key))
        self.priors.configure(text=self.tr("勾选可见旧归属", "Select visible previous") if q else
                               self.tr("勾选全部旧归属", "Select all previous"),
                               state="normal" if any(self.entries[k]["evidence"] == "prior"
                                                     for k in self.visible) else "disabled")
        self.describe()
        self.stats()

    def row(self, key):
        tr, e = self.tr, self.entries[key]
        previous = e["evidence"] == "prior"
        label = tr("旧归属", "Previous") if previous else tr("目录线索", "Folder hint")
        chosen = key in self.selected
        title = single(e["title"]) or key
        if e["archived"]:
            title = tr("归档 · ", "Archived · ") + title
        return dict(values=("[x]" if chosen else "[  ]", label, title, single(e["cwd"])),
                    tags=("picked" if chosen else e["evidence"],))

    def clicked(self, event):
        if self.tree.identify_column(event.x) == "#1" and self.tree.identify_region(event.x, event.y) == "cell":
            self.toggle(self.tree.identify_row(event.y))

    def toggle(self, key):
        if key and key in self.entries and self.tree.exists(key):
            self.selected.symmetric_difference_update({key})
            self.tree.item(key, **self.row(key))
            self.stats()
        return "break"

    def previous(self):
        self.selected.update(k for k in self.visible if self.entries[k]["evidence"] == "prior")
        self.filter()

    def clear(self):
        self.selected.clear()
        self.filter()

    def modified(self, event):
        if self.paste.edit_modified():
            self.paste.edit_modified(False)
            self.stats()

    def stats(self):
        if self.inventory:
            n = sum(bool(s.strip()) for s in self.paste.get("1.0", "end").splitlines())
            shown = ""
        else:
            n = len(self.selected)
            hidden = len(self.selected.difference(self.visible))
            shown = (self.tr(f" · 其中隐藏 {hidden} 条", f" · {hidden} hidden") if hidden else
                     self.tr(f" · 当前显示 {len(self.visible)}", f" · {len(self.visible)} shown"))
        self.count.configure(text=self.tr(f"已选 {n} 条", f"{n} selected") + shown)
        self.preview.configure(state="normal" if self.choice and n else "disabled")

    def finish(self):
        c = self.choice
        if not c:
            return
        try:
            plan = (review.inventory(c, self.paste.get("1.0", "end")) if self.inventory else
                    review.make_plan(c, self.selected))
        except RecoveryError as exc:
            messagebox.showerror("ThreadDelta", self.tr("请核对选择和 ID。", "Check the IDs and selection.") +
                                 "\n" + error_text(self.tr, exc), parent=self.window)
            return
        self.result = (plan, c["target"], c["server"])
        self.window.destroy()

    def show(self):
        self.window.wait_visibility()
        self.window.grab_set()
        focus = self.projects if not self.choice else self.paste if self.inventory else self.search
        focus.focus_set()
        self.window.wait_window()
        return self.result
