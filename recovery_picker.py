"""Review local evidence and build a private selection in memory."""
import tkinter as tk
from tkinter import ttk, messagebox

import recovery_review as review
from recovery_store import RecoveryError


def single(text):
    return " ".join(str(text).split())


class Picker:
    """A second project selection always starts from an empty set."""
    def __init__(self, parent, tr, choices, inventory=False):
        self.tr, self.choices, self.inventory = tr, choices, inventory
        self.selected, self.visible, self.result = set(), [], None
        w = self.window = tk.Toplevel(parent)
        w.title("ThreadDelta · " + tr("核对会话", "Review chats"))
        w.transient(parent)
        w.minsize(660, 460)
        w.geometry("870x610")
        w.bind("<Escape>", lambda e: w.destroy())
        f = ttk.Frame(w, padding=(18, 15))
        f.pack(fill="both", expand=True)
        f.columnconfigure(0, weight=1)
        f.rowconfigure(5, weight=1)
        caption = tr("选择目标项目", "Choose a destination") if inventory else tr(
            "原项目  →  目标项目", "Earlier project  →  Destination")
        if choices and all(c.get("rebuild") for c in choices):
            caption = tr("重建消失的项目（实验性）", "Rebuild missing project (experimental)")
        ttk.Label(f, text=caption, foreground="#086655", font=("TkDefaultFont", 13, "bold")).grid(
            row=0, sticky="w", pady=(0, 5))
        def name(i, c):
            old = "" if inventory else single(c["original"]["name"]) + "  →  "
            if c.get("rebuild"):
                old += tr("新建本地项目 ", "New local project ")
            return f"{i + 1}. {old}{single(c['name'])}    ·    {single(c['target'])}"
        self.projects = ttk.Combobox(f, state="readonly", values=[name(i, c) for i, c in enumerate(choices)])
        self.projects.grid(row=1, sticky="ew")
        self.projects.bind("<<ComboboxSelected>>", self.change)
        self.roots = ttk.Label(f, wraplength=625)
        self.roots.grid(row=2, sticky="ew", pady=5)
        self.info = ttk.Label(f, foreground="#944415", wraplength=625)
        self.info.grid(row=3, sticky="ew", pady=(0, 7))
        if inventory:
            self.paste = tk.Text(f, width=45, height=9, wrap="none", font="TkFixedFont", padx=8, pady=8)
            self.paste.grid(row=5, sticky="nsew")
            self.paste.bind("<<Modified>>", self.modified)
        else:
            self.build_list(f)
        self.detail = tk.Text(f, height=3, width=20, wrap="word", font="TkDefaultFont", background="#edf4f1",
                              foreground="#183632", relief="flat", state="disabled", padx=8, pady=5)
        self.detail.grid(row=6, sticky="ew", pady=6)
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

    def build_list(self, f):
        tr = self.tr
        tools = ttk.Frame(f)
        tools.grid(row=4, sticky="ew", pady=(0, 8))
        ttk.Label(tools, text=tr("搜索", "Find")).pack(side="left")
        self.query = tk.StringVar(self.window)
        self.query.trace_add("write", self.filter)
        ttk.Entry(tools, textvariable=self.query, width=14).pack(side="left", fill="x", expand=True, padx=6)
        self.priors = ttk.Button(tools, text=tr("勾选全部旧归属", "Select all previous"), command=self.previous)
        self.priors.pack(side="left", padx=4)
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
        self.roots.configure(text="   ·   ".join(single(p) for p in c["roots"]) if c else "")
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
        self.priors.configure(state="normal" if n else "disabled")
        if c:
            k, m, b = c["kept"], c["missing"], c["blocked"]
            stats = tr(f"旧归属 {n}   ·   目录线索 {h}   ·   已在目标中 {k}   ·   缺失 {m}   ·   排除 {b}",
                       f"Previous {n}    ·    Folder hints {h}    ·    Already assigned {k}    ·    Missing {m}    ·    Blocked {b}")
            if c.get("rebuild"):
                stats = tr("请至少勾选一条工作目录位于原项目内的旧归属。确认后才会创建无云端关联的新项目。",
                           "Include a previous member in the original folder. Only confirmation creates a new local project without a cloud link.") + "\n" + stats
        else:
            stats = ""
        self.info.configure(text=stats)
        self.query.set("")
        self.describe()

    def describe(self, event=None):
        tr = self.tr
        if self.inventory:
            note = tr("会逐条检查当前归属。缺失、冲突或重复的 ID 会阻止本次恢复。",
                      "Missing, conflicting or duplicate IDs will stop the batch.")
        else:
            item = self.entries.get(self.tree.focus())
            note = tr("点第一列或按空格勾选。目录相同只是一条线索，请逐条核实。可按 ID、标题或路径搜索。",
                      "Click the first column or press Space. Check each folder hint individually. Search by ID, title or path.")
            if item:
                archive = tr("已归档", "Archived") if item["archived"] else ""
                note = f"{item['id']}   {archive}\n{single(item['cwd'])}\n{single(item['title'])}"
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", note)
        self.detail.configure(state="disabled")

    def filter(self, *args):
        q = self.query.get().casefold().strip()
        self.tree.delete(*self.tree.get_children())
        self.visible = [e["id"] for e in self.entries.values()
                        if not q or any(q in e[k].casefold() for k in ("id", "title", "cwd"))]
        for key in self.visible:
            self.tree.insert("", "end", iid=key, **self.row(key))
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
        self.selected.update(k for k, e in self.entries.items() if e["evidence"] == "prior")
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
            shown = self.tr(f"   ·   当前显示 {len(self.visible)}", f"    ·    {len(self.visible)} shown")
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
                                 "\n" + str(exc), parent=self.window)
            return
        self.result = (plan, c["target"], c["server"])
        self.window.destroy()

    def show(self):
        self.window.wait_visibility()
        self.window.grab_set()
        self.window.wait_window()
        return self.result
