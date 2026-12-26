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
def _assistant(home):
    """Use native widgets and real background workers. Supply only file and prompt answers."""
    root = ui.tk.Tk()
    errors = []
    root.report_callback_exception = lambda *args: errors.append(args)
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


def _rebuild(x, old):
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

    with _assistant(x.home) as (app, click), patch.object(ui.messagebox, "showerror") as error:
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


def _reopen_and_undo(x, batch):
    with _assistant(x.home) as (app, click):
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
        choice, batch = _rebuild(x, old)
        _check(ps.snapshot(batch) == before, "Original backup disagrees")
        _restart(x, choice, True)
        _reopen_and_undo(x, batch)
        print("Windows GUI: compatibility, review, rebuild, reopen, recheck and undo passed.")
        _restart(x, choice, False)
        _check(ps.snapshot(batch) == before, "Undo modified backup")
        print("Windows app-server: 39/39 persisted in the rebuilt project. Undo survived restart.")
        print("Read all 41 unique thread bodies after each restart. Both controls and all transcripts stayed intact.")


if __name__ == "__main__":
    exercise()
