"""Local, bilingual desktop front end for reviewed ThreadDelta recovery batches."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import locale
import sys
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from recovery_picker import Picker, error_text, fit_screen, scroll_form
from recovery_audit_ui import AuditDialog
from recovery_members_ui import MembersDialog
from recovery_health_ui import HealthDialog


APP_VERSION = "0.13.0-beta.2"
GREEN, INK, PAPER = "#086655", "#183632", "#f4f6f3"
MUTED, AMBER = "#4c6863", "#944415"


def display(value):
    """Keep a single imported name or path on one line in the preview."""
    return " ".join(str(value).splitlines()).replace("\t", " ")


class Assistant:
    def __init__(self, root, backend, home=None):
        self.root, self.core = root, backend
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.busy = self.history = self.checked = False
        self.chinese = (locale.getlocale()[0] or "").lower().startswith(("zh", "chinese"))
        self.paths = dict(home=home, checklist=None, folder=None)
        self.detected = home
        self.selection = None
        self.inventory = False
        self.rebuild_review = False
        self.titles = tk.BooleanVar(root, value=False)
        self.choices, self.index = [], -1
        self.ack = tk.BooleanVar(root, value=False)
        self.result = self.error = None
        root.after_idle(fit_screen, root, 900, 686)
        root.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style(root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure(".", background=PAPER, foreground=INK)
        style.configure("TButton", background="white", padding=(12, 7))
        style.configure("Go.TButton", background=GREEN, foreground="white", borderwidth=0)
        style.map("Go.TButton", background=[("disabled", "#cbdbd5"), ("active", "#054f43")],
                  foreground=[("disabled", "#496a60")])
        style.configure("Treeview", rowheight=29, background="white", fieldbackground="white")
        style.map("Treeview", background=[("selected", GREEN)], foreground=[("selected", "white")])
        style.configure("TEntry", padding=6)
        style.configure("TCombobox", padding=5)
        style.configure("TProgressbar", background=GREEN, troughcolor="#dae6e1")
        self.frame = None
        self.build()

    def tr(self, zh, en):
        return zh if self.chinese else en

    def build(self):
        if self.frame is not None:
            self.frame.destroy()
        tr = self.tr
        self.root.title("ThreadDelta · " + tr("项目归属恢复", "Project recovery"))
        self.frame, f = scroll_form(self.root, (20, 12), tk=tk, ttk=ttk)
        f.columnconfigure(1, weight=1)
        f.rowconfigure(6, weight=1)
        head = ttk.Frame(f)
        head.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        ttk.Label(head, text="ThreadDelta", font=("TkDefaultFont", 17, "bold"),
                  foreground=GREEN).pack(side="left")
        ttk.Label(head, text=APP_VERSION, foreground=MUTED).pack(side="left", padx=8)
        self.lang = ttk.Button(head, text=tr("English", "中文"), command=self.switch_language)
        self.lang.pack(side="right")
        self.demo = ttk.Button(head, text=tr("试恢复 39 条（模拟）", "Try a 39-chat rehearsal"),
                               command=lambda: self.submit("rehearsal"))
        self.demo.pack(side="right", padx=8)
        if not self.history:
            self.health = ttk.Button(head, text=tr("项目健康检查（只读）…", "Project health (read-only)…"),
                                     style="Go.TButton", command=lambda: self.read_only("health"))
            self.health.pack(side="right")

        nav = ttk.Frame(f)
        nav.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        self.tabs = []
        for i, name in enumerate([tr("恢复项目归属", "Restore memberships"),
                                  tr("重启后复核与撤销", "Recheck and undo")]):
            tab = ttk.Button(nav, text=name, style="Go.TButton" if i == self.history else "TButton",
                             command=lambda i=i: self.switch_page(bool(i)))
            tab.pack(side="left", padx=(0, 5))
            self.tabs.append(tab)

        if not self.history:
            self.audit = ttk.Button(nav, text=tr("只读核对 ID…", "Check IDs (read-only)…"),
                                    command=self.audit_ids)
            self.audit.pack(side="left", padx=(0, 5))
            self.export = ttk.Button(nav, text=tr("从副本导出快照…", "Export from copy…"),
                                     command=self.snapshot)
            self.export.pack(side="right")

        else:
            self.latest = ttk.Button(nav, text=tr("查找最近批次", "Find latest batch"),
                                     command=lambda: self.submit("latest_batch", self.paths["home"]))
            self.latest.pack(side="right")
        detected = self.detected and self.detected == self.paths["home"]
        self.labels = {"home": tr("已识别目录", "Detected home") if detected else tr("Codex 数据目录", "Codex home"),
                       "checklist": tr("私有清单", "Checklist"),
                       "folder": tr("恢复记录目录", "Batch folder")}
        self.pickers = []
        for row, key in enumerate(("home", "folder" if self.history else "checklist"), 2):
            ttk.Label(f, text=self.labels[key]).grid(row=row, column=0, sticky="w", padx=(0, 10))
            path = ttk.Entry(f)
            value = self.paths[key]
            if key == "checklist" and self.selection:
                n = len(self.selection[0]["entries"])
                value = tr(f"已在本窗口核对 {n} 条 · 仅存在内存中", f"{n} chats reviewed here · In memory only")
            path.insert(0, str(value or ""))
            path.configure(state="readonly")
            path.grid(row=row, column=1, sticky="ew", padx=(0, 6), pady=3)
            path.xview_moveto(1.0)
            label = tr("导入清单…", "Import list…") if key == "checklist" else tr("选择…", "Browse…")
            button = ttk.Button(f, text=label, command=lambda k=key: self.pick(k))
            button.grid(row=row, column=2, sticky="ew")
            self.pickers.append(button)

        if not self.history:
            ttk.Label(f, text=tr("目标项目", "Destination")).grid(row=4, column=0, sticky="w")
            self.combo = ttk.Combobox(f, state="readonly", values=[
                f"{i + 1}. {display(p['name'])}   ·   {display(p['target'])}"
                for i, p in enumerate(self.choices)])
            self.combo.grid(row=4, column=1, sticky="ew", padx=(0, 6), pady=4)
            if self.index >= 0:
                self.combo.current(self.index)
            elif self.choices:
                self.combo.set(tr("请从列表中确认一个项目", "Choose the intended project"))
            self.combo.bind("<<ComboboxSelected>>", self.select_target)
            self.preview = ttk.Button(f, text=tr("刷新预览", "Refresh"), command=lambda: self.run("preview"))
            self.preview.grid(row=4, column=2, sticky="ew")

        actions = ttk.Frame(f)
        actions.grid(row=5, column=0, columnspan=3, sticky="ew", pady=8)
        if not self.history:
            sources = ttk.Frame(actions)
            sources.pack(side="top", fill="x", pady=(0, 6))
            self.find = ttk.Button(sources, text=tr("从旧记录找回…", "Find from backup…"),
                                   style="TButton" if self.choice else "Go.TButton", command=self.find_chats)
            self.find.pack(side="left")
            self.rebuild = ttk.Button(sources, text=tr("重建消失的项目…", "Rebuild missing project…"),
                                      command=lambda: self.find_chats(rebuild=True))
            self.rebuild.pack(side="left", padx=5)
            self.manual = ttk.Button(sources, text=tr("粘贴已核实的 ID…", "Paste verified IDs…"),
                                     command=lambda: self.find_chats(True))
            self.manual.pack(side="left")
            self.folders = ttk.Button(sources, text=tr("核对目录线索…", "Review folder clues…"),
                                      command=lambda: self.find_chats(folder_review=True))
            self.folders.pack(side="left", padx=(5, 0))
            self.members = ttk.Button(actions, text=tr("只读浏览项目会话…", "Browse chats (read-only)…"),
                                      command=self.browse_members)
            self.members.pack(side="left", padx=(0, 8))
            self.with_titles = ttk.Checkbutton(actions, variable=self.titles,
                                               text=tr("在核对时读取标题", "Read titles for review"))
            self.with_titles.pack(side="left")
            self.inspect = ttk.Button(actions, text=tr("检查本机兼容性", "Check compatibility"),
                                      command=lambda: self.submit("check_profile", self.paths["home"]))
            self.inspect.pack(side="right")
        self.progress = ttk.Progressbar(actions, mode="indeterminate", length=85)
        self.progress.pack(side="right", fill="x", expand=True, padx=(12, 0))
        panel = ttk.Frame(f)
        panel.grid(row=6, column=0, columnspan=3, sticky="nsew")
        self.detail = tk.Text(panel, height=6, width=20, wrap="char", font="TkDefaultFont", takefocus=False,
                              background="white", foreground=INK, padx=14, pady=10,
                              borderwidth=0, highlightthickness=1, highlightbackground="#cadbd3")
        scroll = ttk.Scrollbar(panel, command=self.detail.yview)
        self.detail.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.detail.pack(side="left", fill="both", expand=True)
        self.detail.tag_configure("title", foreground=GREEN, font=("TkDefaultFont", 12, "bold"),
                                  spacing3=8)
        self.detail.tag_configure("note", foreground=MUTED, spacing3=5)
        self.detail.tag_configure("warn", foreground=AMBER, spacing3=5)
        self.detail.tag_configure("id", font="TkFixedFont", spacing3=3)

        text = tr("我已完全退出 Codex，核对过会话和项目，同意写入两份数据库。",
                  "I quit Codex, reviewed the IDs and approve editing both databases.")
        if self.history and self.can_change("resume") and self.result.get("rebuild") and self.phase == "prepared":
            text = tr("我已退出 Codex，确认继续重建本地项目和恢复所选会话。",
                      "I quit Codex and approve completing this local rebuild and restore.")
        elif self.history and self.can_change("resume"):
            text = (tr("我已退出 Codex，同意继续撤销这批归属。", "I quit Codex and approve completing this undo.")
                    if self.phase == "undoing" else tr("我已退出 Codex，同意继续恢复这批归属。",
                                                       "I quit Codex and approve completing this restore."))
        elif self.history:
            text = tr("我已完全退出 Codex，并选中了要检查的批次。",
                      "I fully quit Codex and selected the correct batch.")
        elif self.creating:
            text = tr("我已退出 Codex，核对过目录和会话，同意新建本地项目并写入两份数据库。",
                      "I quit Codex, reviewed the chats and approve creating a local project in both databases.")
        self.confirm = ttk.Checkbutton(f, text=text, variable=self.ack, command=self.controls)
        self.confirm.grid(row=7, column=0, columnspan=3, sticky="w", pady=(12, 7))
        actions = ttk.Frame(f)
        actions.grid(row=8, column=0, columnspan=3, sticky="ew")
        if self.history:
            self.primary = ttk.Button(actions, text=tr("重启后复核", "Recheck after restart"),
                                      style="Go.TButton", command=lambda: self.run("verify"))
            self.undo = ttk.Button(actions, text=tr("撤销这批变更…", "Undo this batch…"),
                                   command=lambda: self.run("undo"))
            self.undo.pack(side="left")
            resume = tr("完成中断的撤销", "Finish interrupted undo") if self.phase == "undoing" else tr(
                "完成中断的批次", "Finish interrupted batch")
            self.resume = ttk.Button(actions, text=resume, command=lambda: self.run("resume"))
            self.resume.pack(side="left", padx=6)
        else:
            n = self.choice["pending"] if self.choice else 0
            units = "membership" if n == 1 else "memberships"
            label = (tr(f"新建本地项目并恢复 {n} 条", f"Create local project and restore {n}")
                     if self.creating else tr(f"恢复 {n} 条归属", f"Restore {n} {units}"))
            self.primary = ttk.Button(actions, text=label,
                                      style="Go.TButton", command=lambda: self.run("apply"))
        self.primary.pack(side="right")
        self.summary = ttk.Label(actions, foreground=GREEN)
        self.summary.pack(side="right", padx=12)
        self.refresh()

    @property
    def choice(self):
        return self.choices[self.index] if self.index >= 0 else None

    @property
    def creating(self):
        return bool(self.choice and self.choice.get("rebuild"))

    @property
    def phase(self):
        return self.result.get("phase") if self.result else None

    def can_change(self, op):
        if not self.checked or not self.result or self.result.get("blocked"):
            return False
        if op == "resume":
            return self.phase in ("prepared", "undoing")
        return op == "undo" and self.phase == "restored" and self.result["status"] == "restored"

    def describe_batch(self, line):
        r, tr, phase = self.result, self.tr, self.phase
        status = r["status"]
        if "dest" in r:
            dest = r["dest"]
            line(display(dest["name"]) + "    ·    " + display(dest["target"]), "title")
            line("   ·   ".join(display(p) for p in dest["roots"]))
        line(tr("当前关联", "Currently assigned") + f"    {r['verified']} / {r['total']}", "title")
        if r.get("blocked"):
            if r["blocked"] == "backup":
                reason = tr("批次备份缺失、已更改或无法读取。请核对原批次文件夹和两份备份，再重新复核。",
                            "A batch backup is missing, changed or unreadable. Check both original backup files in this batch folder and recheck.")
            elif r["blocked"] == "assignment":
                reason = tr("桌面端的归属记录已被编辑。请单独检查，保留后续变更。",
                            "A Desktop assignment was edited. Review it separately to preserve the later changes.")
            else:
                reason = tr("当前归属与批次记录不一致。请单独核对相关会话。",
                            "Memberships differ from the recorded batch. Check the affected chats separately.")
            action = (tr("暂时无法撤销。", "Undo unavailable. ") if phase == "restored" else
                      tr("暂时无法继续中断的操作。", "Resume unavailable. "))
            line(action + reason, "warn")
            return
        if r.get("rebuild"):
            if phase == "prepared":
                line(tr("继续操作将完成新本地项目的登记和会话关联。",
                        "Resuming completes the new local project registration and chat assignments."), "warn")
            line(tr("撤销仅还原本批修改的会话归属，保留新建的本地项目。",
                    "Undo reverses the membership changes and keeps the new local project."), "warn")
        if phase in ("prepared", "undoing"):
            line(tr("上次操作在写入完成标记前中断。", "The previous operation stopped before final confirmation."), "warn")
            if status == "reverted":
                line(tr("当前归属与本批执行前一致。", "Memberships match the pre-batch state."))
            elif status == "restored":
                line(tr("两份记录都已指向目标项目。", "Both records already point to the destination."))
            else:
                line(tr("有归属未对上。", "Some memberships disagree."), "warn")
            if phase == "undoing":
                line(tr("继续将完成撤销，仅还原本批改过的归属。",
                        "Resuming will finish undoing only this batch’s changes."), "warn")
            else:
                line(tr("继续将完成恢复，把选中的会话关联到目标项目。",
                        "Resuming will finish restoring the reviewed chats to the destination."), "warn")
        elif status != phase:
            line(tr("记录显示操作已完成，但当前归属与保存的结果不同。请单独核查。",
                    "Memberships changed after the recorded operation. Check them separately."), "warn")
            if status == "reverted":
                line(tr("归属已回到原状，未记录本工具成功撤销。",
                        "Original memberships are present. No completed undo was recorded."), "warn")
        elif phase == "reverted":
            line(tr("本批变更已撤销，原有归属保留。", "Batch reverted. Existing memberships retained."), "title")
        else:
            line(tr("清单内的会话在两份记录中都属于目标项目。", "Both stores agree for every ID in the checklist."))

    def refresh(self):
        t, tr = self.detail, self.tr
        t.configure(state="normal")
        t.delete("1.0", "end")

        def line(text, tag="note"):
            t.insert("end", text + "\n", tag)

        if self.error:
            line(tr("操作未完成", "Operation incomplete"), "warn")
            line(self.error)
        if self.history:
            if self.result:
                self.describe_batch(line)
            if not self.paths["folder"]:
                line(tr("请确认 Codex 数据目录，再点「查找最近批次」或手动选择批次文件夹。",
                        "Check the Codex home, then choose Find latest batch or browse to a batch folder."), "title")
            elif not self.checked:
                if self.phase == "restored":
                    line(tr("请重启 Codex 并打开重要会话。再次完全退出后，复核本批。",
                            "Restart Codex, open important chats, then fully quit it and recheck this batch."))
                line(tr("请先复核所选批次，再决定是否继续中断的操作或撤销。",
                        "Recheck the selected batch before resuming or undoing it."))
            line(tr("批次目录含私人数据库备份，请妥善保管。", "Keep the batch folder private. It contains database backups."))
            if self.paths["folder"]:
                line(str(self.paths["folder"]), "id")
        elif self.choice:
            p = self.choice
            if self.creating:
                line(tr("将新建本地项目（实验性）", "Create a new local project (experimental)"), "warn")
                line(tr("项目使用新 ID，不继承原云端关联。撤销只还原会话归属，会保留新项目。",
                        "The project gets a fresh ID without the old cloud link. Undo restores memberships and keeps the new project."), "warn")
            line(display(p["name"]), "title")
            line(f"Desktop ID   {display(p['target'])}\nServer ID     {display(p['server'])}", "id")
            for path in p["roots"]:
                line(display(path))
            line(tr("实验性操作会修改两份数据库。完整备份包含敏感信息，保存在 .threaddelta-recovery 下。请勿分享，执行期间保持 Codex 关闭。",
                    "This experimental operation edits both databases. Full backups in .threaddelta-recovery contain sensitive data. Keep them private and leave Codex closed."), "warn")
            if not p["pending"]:
                line(tr("这些会话都已在目标项目中，无需再次恢复。",
                        "All reviewed chats already belong to this project. No restore is needed."), "title")
            line(tr("会话 ID 及入选依据", "Chat IDs and evidence"), "title")
            for item in p["entries"]:
                evidence = {"prior": tr("旧归属", "Previous assignment"), "hint": tr("目录线索", "Folder hint"),
                            "inventory": tr("自备名单", "Independent list")}.get(item["evidence"], "—")
                state = tr("保留", "Keep") if item["state"] == "kept" else tr("恢复", "Restore")
                line(f"{state:8} {display(item['id'])}    {evidence}", "id")
        elif self.choices:
            line(tr("找到多个匹配项目，请从「目标项目」列表选一个，再核对项目 ID 和路径。",
                    "Several projects match. Select a destination above and check its ID and folders."), "title")
        else:
            line(tr("检查项目有没有变化", "Check for project changes"), "title")
            line(tr("完全退出 Codex，确认数据目录。点「项目健康检查（只读）…」查看异常，保存快照或对比早期记录。快照不含聊天正文。",
                    "Quit Codex and confirm the profile. Choose Project health (read-only) to see discrepancies, save a baseline or compare earlier records. Snapshots exclude messages."))
            line(tr("想知道项目里还有哪些会话？点「只读浏览项目会话…」，可筛选归档和未归属记录。",
                    "Looking for a particular chat? Browse chats (read-only) includes archived and unassigned records."))
            line(tr("已经手动恢复？", "Already restored your chats?"), "title")
            line(tr("完全退出 Codex，核对上方目录，点「只读核对 ID…」并粘贴原始 ID 清单。无需恢复记录。",
                    "Quit Codex, confirm the folder above and choose Check IDs (read-only) to compare your original list. No recovery batch needed."))
            line(tr("恢复前的准备", "Prepare a reviewed batch"), "title")
            line(tr("第一次使用？右上角可用临时数据演练项目重建、会话恢复和撤销。",
                    "First time? Try the rehearsal above. It uses a temporary profile and never reads your Codex files."))
            line(tr("1. 完全退出 Codex，核对上方目录，点「检查本机兼容性」。若未识别，请选择 .codex 文件夹。",
                    "1. Quit Codex, select your .codex folder if needed and click Check compatibility."))
            line(tr("2. 如果项目已消失且原文件夹还在，点「重建消失的项目」（实验性）。如果目标项目已存在，点「从旧记录找回」。",
                    "2. If the project is gone and the original folders still exist, choose Rebuild missing project (experimental). For an existing destination, choose Find from backup."))
            line(tr("3. 载入故障前的 .codex-global-state.json、JSON 备份或项目快照。已有项目也可直接粘贴 ID 或导入清单。",
                    "3. Open an earlier .codex-global-state.json, JSON backup or project snapshot. For existing projects you can also paste verified IDs or import a checklist."))
            line(tr("先备份整个目录。选中会话只会生成预览，确认恢复后才会修改本地数据库。",
                    "Keep a separate profile backup. Selection opens a preview. Only a confirmed restore changes memberships."), "warn")
        t.configure(state="disabled")
        self.controls()

    def controls(self):
        ready = not self.busy
        home = self.paths["home"]

        def enable(widget, ok=True):
            widget.configure(state="normal" if ready and ok else "disabled")

        for widget in [self.lang, self.demo, *self.tabs, *self.pickers]:
            enable(widget)
        if self.history:
            enable(self.latest, home)
            can_review = home and self.paths["folder"]
            for op in ("resume", "undo"):
                enable(getattr(self, op), can_review and self.ack.get() and self.can_change(op))
        else:
            enable(self.export)
            enable(self.health, home)
            enable(self.audit, home)
            enable(self.members, home)
            enable(self.inspect, home)
            enable(self.find, home)
            enable(self.rebuild, home)
            enable(self.manual, home)
            enable(self.folders, home)
            enable(self.with_titles, home)
            enable(self.preview, home and (self.selection or self.paths["checklist"]))
            self.combo.configure(state="readonly" if ready and self.choices else "disabled")
            can_review = self.choice and self.choice["pending"] > 0
        enable(self.confirm, can_review)
        enable(self.primary, can_review and self.ack.get())
        text = ""
        if self.busy:
            text = self.tr("正在处理，请稍候…", "Working…")
        elif not self.history and self.choice:
            n, k = len(self.choice["entries"]), self.choice["kept"]
            text = self.tr(f"共 {n} 条 · 已在项目中 {k} 条", f"{n} total · {k} already assigned")
        self.summary.configure(text=text)

    def switch_language(self):
        self.ack.set(False)
        self.chinese = not self.chinese
        self.build()

    def switch_page(self, history):
        if self.busy or self.history == history:
            return
        self.history, self.error = history, None
        self.checked = False
        self.ack.set(False)
        self.build()

    def select_target(self, event):
        self.index = event.widget.current()
        self.ack.set(False)
        self.build()

    def pick(self, key):
        if self.busy:
            return
        self.ack.set(False)
        self.controls()
        params = dict(parent=self.root, title=self.labels[key])
        if key == "checklist":
            path = filedialog.askopenfilename(**params, filetypes=[("JSON", "*.json")])
        else:
            path = filedialog.askdirectory(**params, mustexist=True)
        if not path:
            return
        if key == "home" and self.paths["home"] and self.paths["home"] != Path(path):
            self.paths["folder"] = self.paths["checklist"] = None
        if key in ("home", "checklist"):
            self.selection = None
            self.rebuild_review = False
            if key == "home":
                self.titles.set(False)
        self.paths[key] = Path(path)
        self.choices, self.index, self.error, self.result = [], -1, None, None
        self.checked = False
        self.ack.set(False)
        self.build()
        if not self.history and self.paths["home"] and self.paths["checklist"]:
            self.run("preview")

    def audit_ids(self):
        self.read_only("audit_targets")

    def browse_members(self):
        self.read_only("members", self.titles.get() is True)

    def read_only(self, op, *args):
        home = self.paths["home"]
        if self.busy or self.history or not home or op not in ("audit_targets", "members", "health"):
            return
        # The independent check never supplies a plan or consent for a write.
        self.ack.set(False)
        self.titles.set(False)
        self.checked = self.rebuild_review = self.inventory = False
        self.choices, self.index, self.error, self.result = [], -1, None, None
        self.selection, self.paths["checklist"] = None, None
        self.build()
        self.submit(op, home, *args)

    def health_result(self, future):
        tr = self.tr
        try:
            report = future.result()
            while True:
                action = HealthDialog(self.root, tr, report).show()
                if action == "compare":
                    earlier = filedialog.askopenfilename(
                        parent=self.root, title=tr("选择同一数据目录的早期快照或旧版 JSON",
                                                    "Earlier snapshot or legacy JSON for this profile"),
                        filetypes=[("JSON / BAK", ("*.json", "*.bak")), ("All files", "*")])
                    if not earlier:
                        continue
                    self.read_only("health", Path(earlier))
                elif action == "current":
                    self.read_only("health")
                elif action == "save":
                    output = filedialog.asksaveasfilename(
                        parent=self.root, title=tr("在 Codex 目录外保存私人快照（含 ID、项目名和路径）",
                                                    "Save outside Codex · Private IDs, project names and paths"),
                        initialdir=str(self.paths["home"].parent),
                        initialfile=datetime.now().strftime("ThreadDelta-%Y%m%d-%H%M%S.json"),
                        defaultextension=".json", filetypes=[("JSON", "*.json")])
                    if not output:
                        continue
                    self.submit("save_baseline", self.paths["home"], Path(output))
                break
        except self.core.RecoveryError as exc:
            self.error = error_text(tr, exc)
        except Exception as exc:
            self.error = tr("无法完成项目健康检查。", "Could not complete project health check.") + f" ({type(exc).__name__})"
        if not self.busy:
            self.refresh()

    def find_chats(self, inventory=False, *, rebuild=False, folder_review=False):
        home = self.paths["home"]
        if self.busy or self.history or not home or sum((inventory, rebuild, folder_review)) > 1:
            return
        self.ack.set(False)
        self.controls()
        baseline = None
        if not inventory and not folder_review:
            path = filedialog.askopenfilename(parent=self.root, initialdir=str(home), title=self.tr(
                "故障前的项目记录或快照", "Earlier project records or snapshot"),
                filetypes=[("JSON / BAK", ("*.json", "*.bak")), ("All files", "*")])
            if not path:
                return
            baseline = Path(path)
        self.inventory = inventory
        self.rebuild_review = rebuild
        self.selection, self.paths["checklist"] = None, None
        self.choices, self.index, self.error = [], -1, None
        self.ack.set(False)
        self.build()
        titles = bool(self.titles.get()) and not inventory
        if folder_review:
            self.submit("scan_folders", home, titles)
        elif rebuild:
            self.submit("scan", home, baseline, titles, True)
        else:
            self.submit("scan", home, baseline, titles)

    def finish_scan(self, future):
        self.controls()
        try:
            choices = [c for c in future.result() if bool(c.get("rebuild")) == self.rebuild_review]
            if not choices:
                raise self.core.RecoveryError(self.tr("找不到符合条件的项目。请核对旧记录。",
                                                      "No eligible projects. Check the earlier snapshot."))
            dialog = Picker(self.root, self.tr, choices, self.inventory)
            self.selection = dialog.show()
        except self.core.RecoveryError as exc:
            self.error = error_text(self.tr, exc)
        except Exception as exc:
            self.error = self.tr("无法打开核对窗口。", "Could not open review.") + f" ({type(exc).__name__})"
        self.build()
        if self.selection:
            self.run("preview")

    def snapshot(self):
        if self.busy or self.history:
            return
        tr = self.tr
        source = filedialog.askdirectory(parent=self.root, mustexist=True, title=tr(
            "选择已离线备份的数据库副本目录", "Choose a folder containing offline database copies"))
        if not source:
            return
        output = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json",
                                              filetypes=[("JSON", "*.json")],
                                              title=tr("新建私有快照", "Save a new private snapshot"))
        if not output:
            return
        titles = messagebox.askyesnocancel("ThreadDelta", tr(
            "快照包含会话 ID、项目名和本地路径，请自行保管。是否额外包含可能有私人内容的会话标题？",
            "This private snapshot includes IDs, project names and paths. Keep it local. "
            "Also include chat titles, which may contain private text?"), default="no", parent=self.root)
        if titles is not None:
            self.submit("export_snapshot", Path(source), Path(output), titles)

    def run(self, op):
        home, plan, folder = (self.paths[k] for k in ("home", "checklist", "folder"))
        if self.selection:
            plan = self.selection[0]
        if self.busy or not home or (op != "preview" and not self.ack.get()):
            return
        if op in ("verify", "undo", "resume"):
            if not self.history or not folder:
                return
            if op != "verify" and not self.can_change(op):
                return
            if op == "undo":
                question = self.tr("要撤销这批变更吗？", "Undo the changes from this batch?")
                if self.result.get("rebuild"):
                    question = self.tr("要撤销本批会话归属吗？新建的本地项目会保留。",
                                       "Undo this batch’s memberships? The new local project will remain.")
                if not messagebox.askyesno("ThreadDelta", question + f"\n\n{home}\n\n{folder}",
                                           parent=self.root, default="no"):
                    return
            args = (home, folder, self.phase) if op == "resume" else (home, folder)
        else:
            if self.history or not plan:
                return
            args = (home, plan)
            if op == "apply":
                if not self.choice or not self.choice["pending"]:
                    return
                if self.creating != self.rebuild_review or (self.creating and not self.selection):
                    return
                args += (self.choice["target"], self.choice["token"])
        self.submit(op, *args)

    def submit(self, op, *args):
        if self.busy:
            return
        self.busy = True
        self.ack.set(False)
        self.controls()
        self.progress.start()
        # Capture immutable arguments. Only the Tk main thread touches widgets.
        try:
            future = self.pool.submit(getattr(self.core, op), *args)
        except Exception:
            self.busy = False
            self.progress.stop()
            self.error = self.tr("任务未能启动，请关闭后重试。", "Could not start the task. Reopen the assistant.")
            self.refresh()
            return
        self.root.after(60, self.poll, op, future)

    def poll(self, op, future):
        if not future.done():
            self.root.after(60, self.poll, op, future)
            return
        self.busy = False
        self.progress.stop()
        if op in ("scan", "scan_folders"):
            self.finish_scan(future)
            return
        if op == "health":
            self.health_result(future)
            return
        if op == "save_baseline":
            self.controls()
            try:
                result = future.result()
                messagebox.showinfo("ThreadDelta", self.tr(
                    "已保存私人快照，包含项目名、ID 和路径。下次在项目健康检查中点「对比早期快照…」。请另外备份聊天文件。",
                    "Private baseline saved with names, IDs and paths. Choose Compare earlier snapshot in Project health next time. Back up your chat files separately.")
                    + "\n\n" + str(result["file"]), parent=self.root)
            except Exception as exc:
                self.error = error_text(self.tr, exc) if isinstance(exc, self.core.RecoveryError) else type(exc).__name__
                self.refresh()
            return
        if op in ("audit_targets", "members"):
            try:
                items = future.result()
                dialog = MembersDialog if op == "members" else AuditDialog
                dialog(self.root, self.tr, self.paths["home"], items).show()
            except self.core.RecoveryError as exc:
                self.error = error_text(self.tr, exc)
            except Exception as exc:
                self.error = self.tr("无法打开只读核对窗口。", "Could not open the read-only check.") + f" ({type(exc).__name__})"
            self.refresh()
            return
        if op == "check_profile":
            self.controls()
            from recovery_check import describe
            try:
                report = describe(future.result(), self.tr)
            except Exception as exc:
                report = error_text(self.tr, exc) if isinstance(exc, self.core.RecoveryError) else type(exc).__name__
                messagebox.showerror("ThreadDelta", self.tr(
                    "无法完成兼容性检查。请确认已完全退出 Codex。", "Could not finish the check. Fully quit Codex first.")
                    + "\n\n" + report, parent=self.root)
            else:
                messagebox.showinfo("ThreadDelta", report, parent=self.root)
            return
        if op == "rehearsal":
            self.controls()
            try:
                data = future.result()
                n, k, u = data["verified"], data["controls"], data["undone"]
                messagebox.showinfo("ThreadDelta", self.tr(
                    f"演练通过。已验证备份、重建本地项目，恢复 {n}/39 条，另 {k} 条未改动。已撤销 {u} 条归属。\n\n演练只使用临时数据库，未启动 Codex。",
                    f"Backup verified. Rebuilt a local project, restored {n}/39 chats and left {k} controls unchanged. Undid {u} memberships.\n\nThe rehearsal used temporary databases only. Codex was never started."), parent=self.root)
            except Exception as exc:
                messagebox.showerror("ThreadDelta", self.tr(
                    "模拟恢复未通过。请暂时使用只读检查。", "Rehearsal failed. Use read-only checks for now.") +
                    " (" + (str(exc) if isinstance(exc, self.core.RecoveryError) else type(exc).__name__) + ")",
                    parent=self.root)
            return
        if op == "export_snapshot":
            self.controls()
            self.snapshot_result(future)
            return
        self.result = self.error = None
        self.checked = False
        if op == "latest_batch":
            self.paths["folder"] = None
        self.choices, self.index = [], -1
        try:
            data = future.result()
            if op == "latest_batch":
                self.paths["folder"] = data
            elif op == "preview":
                data = [c for c in data if bool(c.get("rebuild")) == self.rebuild_review]
                if self.selection:
                    # Never substitute another project, even one sharing the same roots.
                    _, target, server = self.selection
                    data = [c for c in data if c["target"] == target and c["server"] == server]
                self.choices = data
                if len(data) == 1:
                    self.index = 0
                if not data:
                    self.error = self.tr("找不到符合条件的本地项目。请核对原始目录和目标项目。",
                                         "No eligible local project. Check the original folders and destination.")
            elif op == "apply" and not data.get("folder"):
                messagebox.showinfo("ThreadDelta", self.tr("所有会话均已在项目中。", "All IDs already belong to the target."), parent=self.root)
            else:
                self.result, self.history = data, True
                self.checked = op == "verify"
                if op == "apply" and data.get("folder"):
                    self.paths["folder"] = Path(data["folder"])
                    self.selection = None
                    self.rebuild_review = False
        except self.core.RecoveryError as exc:
            self.error = error_text(self.tr, exc)
            if getattr(exc, "folder", None):
                self.paths["folder"], self.history = Path(exc.folder), True
        except Exception as exc:
            self.error = self.tr("请检查文件权限和批次记录，重新预览。", "Check file permissions and batch records. Refresh the preview.") + f" ({type(exc).__name__})"
        finally:
            self.build()

    def snapshot_result(self, future):
        tr = self.tr
        try:
            data = future.result()
            note = tr("已保存。可在 ThreadDelta.html 的「项目归属」中载入。", "Saved. Load this file in ThreadDelta.html under Project membership.")
            if not (data["desktop"] and data["server"]):
                note += tr("\n仅含一份来源，无法完整复核。", "\nOnly one store was available. Full verification requires both.")
            messagebox.showinfo("ThreadDelta", note + "\n\n" + str(data["file"]), parent=self.root)
        except self.core.RecoveryError as exc:
            messagebox.showerror("ThreadDelta", error_text(self.tr, exc), parent=self.root)
        except Exception:
            messagebox.showerror("ThreadDelta", tr("导出失败，请检查副本和输出路径。",
                                                    "Check the offline copies and destination path."), parent=self.root)

    def close(self):
        if not self.busy:
            self.pool.shutdown(wait=False)
            self.root.destroy()


def main():
    import recovery
    from recovery_home import detect_home
    if sys.argv[1:] == ["--self-test"]:
        from recovery_smoke import exercise
        try:
            exercise(Assistant)
        except Exception:
            if not getattr(sys, "frozen", False):
                raise
            sys.exit(1)
        return
    root = tk.Tk()
    if sys.version_info < (3, 11):
        root.withdraw()
        messagebox.showerror("ThreadDelta", "Please use Python 3.11 or later. 请使用 Python 3.11 或更高版本。", parent=root)
        root.destroy()
        sys.exit(1)
    if sys.platform == "win32":
        icon = Path(__file__).resolve().parent / "assets" / "threaddelta.ico"
        if icon.is_file():
            root.iconbitmap(str(icon))
    Assistant(root, recovery, detect_home())
    root.mainloop()


if __name__ == "__main__":
    main()
