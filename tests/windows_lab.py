"""Exercise the Windows Codex app-server with an isolated, synthetic profile in CI.

Use only on a disposable GitHub-hosted Windows runner. The pinned official CLI
creates the state database. No signed-in Desktop client, model or turns are used.
"""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from contextlib import contextmanager
from unittest.mock import patch

from rebuild_lab import _remove_fixture_target, _restart
from recovery_lab import _check, _RecoveryLab
import project_snapshot as ps
import recovery as core
import recovery_gui as ui


@contextmanager
def _assistant(parent, home):
    """Use native widgets and real background workers. Supply only file and prompt answers."""
    root = ui.tk.Toplevel(parent)
    errors = []
    parent.report_callback_exception = lambda *args: errors.append(args)
    app = ui.Assistant(root, core, home)
    app.chinese = True
    app.build()
    root.update()

    def click(button):
        _check(not button.instate(["disabled"]), "Unavailable control " + str(button.cget("text")))
        button.invoke()
        deadline = time.monotonic() + 25
        while app.busy and not errors and time.monotonic() < deadline:
            root.update()
            time.sleep(0.01)
        if errors:
            raise errors[0][1]
        _check(not app.busy and not app.error, app.error or "Background worker timed out")

    try:
        yield app, click
    finally:
        app.pool.shutdown(wait=True)
        root.destroy()


def _rebuild(parent, x, old):
    show = ui.Picker.show

    def open_review(picker):
        def choose():
            try:
                _check(len(picker.entries) == 39 and not picker.selected, "Wrong initial set")
                picker.priors.invoke()
                _check(picker.selected == set(x.ids[:20]), "Unreviewed folder hints were selected")
                for tid in x.ids[20:]:
                    picker.toggle(tid)
                picker.preview.invoke()
            finally:
                if picker.window.winfo_exists():
                    picker.window.destroy()
        picker.window.after(300, choose)
        return show(picker)

    with _assistant(parent, x.home) as (app, click), patch.object(ui.messagebox, "showerror") as error:
        with patch.object(ui.messagebox, "showinfo") as info:
            click(app.inspect)
            error.assert_not_called()
            _check("41" in info.call_args.args[1], "Wrong profile count")
        with patch.object(ui.filedialog, "askopenfilename", return_value=str(old)), \
                patch.object(ui.Picker, "show", open_review):
            click(app.rebuild)
        error.assert_not_called()
        _check(app.creating and app.choice["pending"] == 39 and app.primary.instate(["disabled"]),
               "Preview or confirmation failed")
        choice = app.choice
        app.confirm.invoke()
        click(app.primary)
        _check(app.history and app.result["verified"] == 39, "Wrong post-write count")
        return choice, app.paths["folder"]


def _health_from_gui(parent, x, earlier, *, save=False):
    """Save a private inventory, then revisit it on a fresh launch after undo."""
    show = ui.HealthDialog.show
    seen = []

    def drive(dialog):
        def select():
            try:
                summary = dialog.report["summary"]
                seen.append(summary["compared"])
                if summary["compared"]:
                    _check(summary["counts"] == {"lost": 39}, "Unexpected health findings after undo")
                    dialog.query.set(x.ids[3])
                    _check(len(dialog.tree.get_children()) == 1 and
                           x.ids[3] in dialog.detail.get("1.0", "end"), "Health result or suggestion missing")
                    dialog.done.invoke()
                else:
                    _check(not summary["counts"], "Unexpected current discrepancies")
                    (dialog.save if save else dialog.compare).invoke()
            finally:
                if dialog.window.winfo_exists():
                    dialog.close()
        dialog.window.after(300, select)
        return show(dialog)

    with _assistant(parent, x.home) as (app, click), patch.object(ui.HealthDialog, "show", drive), \
            patch.object(ui.filedialog, "askopenfilename", return_value=str(earlier)), \
            patch.object(ui.filedialog, "asksaveasfilename", return_value=str(earlier)), \
            patch.object(ui.messagebox, "showinfo") as info:
        click(app.health)
        if save:
            info.assert_called_once()
        _check(seen == ([False] if save else [False, True]) and earlier.is_file(), "Health flow incomplete")
        _check(not app.selection and app.primary.instate(["disabled"]), "Health check enabled a restore")


def _browse_from_gui(parent, x):
    show = ui.MembersDialog.show
    checked = []

    def inspect(dialog):
        def select():
            try:
                def choose(i):
                    dialog.projects.current(i)
                    dialog.projects.event_generate("<<ComboboxSelected>>")
                    dialog.window.update_idletasks()

                choose(0)
                _check(set(dialog.tree.get_children()) == set(x.ids), "Wrong membership inventory")
                _check(not dialog.report["titles"], "Read titles without consent")
                dialog.query.set(x.ids[13])
                _check(dialog.tree.get_children() == (x.ids[13],), "Filter mismatch")
                choose(1)
                _check(set(dialog.tree.get_children()) == set(x.controls), "Wrong unassigned group")
                checked.append(True)
            finally:
                dialog.close()
        dialog.window.after(300, select)
        return show(dialog)

    with _assistant(parent, x.home) as (app, click), patch.object(ui.MembersDialog, "show", inspect):
        click(app.members)
        _check(checked and not app.selection and app.primary.instate(["disabled"]), "Invalid browse state")
    print("Windows GUI: found 39 members and two controls without a supplied ID list.")


def _audit_from_gui(parent, x):
    """A fresh launch, no batch selected. Drive the native modal and worker."""
    show = ui.AuditDialog.show
    reports = []

    def open_audit(dialog):
        w = dialog.window
        deadline = time.monotonic() + 15

        def finish():
            if dialog.busy and time.monotonic() < deadline:
                w.after(60, finish)
                return
            try:
                _check(dialog.result is not None, "Native ID check failed")
                _check(dialog.issues_only.get() and dialog.tree.get_children() == (x.controls[0],),
                       "Expected the substituted ID alone")
                reports.append(dialog.result)
            finally:
                if dialog.busy:
                    w.destroy()
                else:
                    dialog.close()

        def enter():
            try:
                dialog.projects.current(0)
                dialog.projects.event_generate("<<ComboboxSelected>>")
                dialog.paste.insert("1.0", "\n".join(x.ids[:-1] + x.controls[:1]))
                w.update()
                dialog.run.invoke()
            finally:
                w.after(60, finish)

        w.after(300, enter)
        return show(dialog)

    with _assistant(parent, x.home) as (app, click), patch.object(ui.AuditDialog, "show", open_audit):
        click(app.audit)
        _check(len(reports) == 1 and reports[0]["counts"]["verified"] == 38 and reports[0]["extras"] == 1,
               "Unexpected counts from native ID check")
        _check(not app.paths["folder"] and app.primary.instate(["disabled"]) and not app.ack.get(),
               "Independent ID check prepared a write")
    print("Windows GUI: checked 39 IDs with no receipt, displayed one mismatch and one extra.")


def _reopen_and_undo(parent, x, batch):
    with _assistant(parent, x.home) as (app, click):
        app.tabs[1].invoke()
        click(app.latest)
        _check(app.paths["folder"] == batch, "Did not find the new batch after reopening")
        app.confirm.invoke()
        _check(app.undo.instate(["disabled"]), "Undo enabled before verification")
        click(app.primary)
        _check(app.checked and app.result["verified"] == 39, "Rebuilt project lost members")
        app.confirm.invoke()
        with patch.object(ui.messagebox, "askyesno", return_value=True) as confirm:
            click(app.undo)
            confirm.assert_called_once()
        _check(app.result["status"] == "reverted", "GUI undo did not complete")


def exercise():
    if (sys.platform != "win32" or os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"):
        raise RuntimeError("Use the Windows recovery workflow on a hosted runner")
    binary = Path(os.environ["RUNNER_TEMP"]) / "td-codex.exe"
    # Reuse the Tcl interpreter. A worker collecting an earlier Tk interpreter
    # can abort the process with Tcl_AsyncDelete when a new session starts.
    parent = ui.tk.Tk()
    parent.withdraw()
    try:
        _exercise(parent, binary)
    finally:
        parent.destroy()


def _exercise(parent, binary):
    with tempfile.TemporaryDirectory(prefix="ThreadDelta 复核 ") as directory:
        x = _RecoveryLab(Path(directory).resolve(), str(binary))
        choice, = core.preview(x.home, x.checklist)
        _check(choice["pending"] == 39, "Wrong existing project preview")
        result = core.apply(x.home, x.checklist, choice["target"], choice["token"])
        batch = Path(result["folder"])
        x.check_after(restored=True)
        _check(core.verify(x.home, batch)["verified"] == 39, "Wrong result after restart")
        core.undo(x.home, batch)
        x.check_after(restored=False)
        print("Windows app-server: 39/39 persisted under the existing project. Undo survived restart.")

        _remove_fixture_target(x)
        before = ps.snapshot(x.home)
        old = x.home.parent / "旧记录.json.bak"
        old.write_text(json.dumps({
            ps.PROJECTS: {"old": dict(id="old", name="项目 Atlas", rootPaths=[str(x.repo)])},
            ps.ASSIGNMENTS: {tid: dict(projectKind="local", projectId="old") for tid in x.ids[:20]},
        }), encoding="utf-8")
        choice, batch = _rebuild(parent, x, old)
        _check(ps.snapshot(batch) == before, "Original backup disagrees")
        _restart(x, choice, True)
        _browse_from_gui(parent, x)
        _audit_from_gui(parent, x)
        earlier = x.home.parent / "重启后.json"
        _health_from_gui(parent, x, earlier, save=True)
        _reopen_and_undo(parent, x, batch)
        print("Windows GUI: compatibility, review, rebuild, reopen, recheck and undo passed.")
        _restart(x, choice, False)
        _health_from_gui(parent, x, earlier)
        print("Windows GUI: saved baseline and found exactly 39 lost memberships after undo.")
        _check(ps.snapshot(batch) == before, "Undo modified backup")
        print("Windows app-server: 39/39 persisted in the rebuilt project. Undo survived restart.")
        print("Read all 41 unique thread bodies after each restart. Both controls and all transcripts stayed intact.")


if __name__ == "__main__":
    exercise()
