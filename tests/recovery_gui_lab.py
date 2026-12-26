"""Drive recovery GUI callbacks through the real offline Codex lab.

Linux + libseccomp + Python with Tk + Node + a compatible Codex CLI.
The Tk surface and dialogs are simulated. Worker threads, the recovery engine,
SQLite and Codex app-server are real. All chats and Desktop settings are fake.
"""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from recovery_lab import lab
from test_recovery_gui import GuiTests, ui
import recovery


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def exercise():
    with lab() as x:
        test = GuiTests()
        try:
            test.setUp()
            assistant = test.app
            assistant.core = recovery

            def run(operation, click):
                # Close each worker before spawning the next isolated Codex server.
                with ThreadPoolExecutor(max_workers=1) as pool:
                    assistant.pool = pool
                    click()
                    check(assistant.busy, "The GUI did not start " + operation)
                    _, callback, op, future = test.root.after.call_args.args
                    check(op == operation, "Wrong worker operation")
                    future.result(timeout=30)
                    callback(op, future)
                    check(not assistant.busy and not assistant.error, "GUI failed at " + op)

            output = x.home.parent / "private-snapshot.json"
            ui.filedialog.askdirectory.return_value = str(x.home)
            ui.filedialog.asksaveasfilename.return_value = str(output)
            ui.messagebox.askyesnocancel.return_value = False
            run("export_snapshot", assistant.snapshot)
            check(json.loads(output.read_text(encoding="utf-8")) == x.initial_state,
                  "The private snapshot must contain both original stores")
            check(ui.messagebox.showinfo.called, "No snapshot confirmation was displayed")

            test.folder("home", str(x.home))
            ui.filedialog.askopenfilename.return_value = str(x.checklist)
            run("preview", lambda: assistant.pick("checklist"))
            check(assistant.choice["pending"] == 39 and assistant.choice["target"] == x.target,
                  "Unexpected number of changes or destination")
            rendered = test.text()
            check(all(tid in rendered for tid in x.ids) and not any(tid in rendered for tid in x.controls),
                  "GUI review must list all 39 approved IDs and neither control")
            check(not test.enabled(assistant.primary), "Apply enabled before consent")
            print("Exported both stores and previewed 39 reviewed chats.")

            test.consent()
            run("apply", lambda: assistant.run("apply"))
            check(assistant.phase == "restored" and assistant.result["verified"] == 39,
                  "GUI failed to confirm all 39 memberships")
            check(Path(assistant.result["folder"]) == assistant.paths["folder"],
                  "Batch folder missing after apply")
            x.check_after(restored=True)

            test.consent()
            check(not test.enabled(assistant.undo), "Undo allowed before explicit recheck")
            run("verify", lambda: assistant.run("verify"))
            check(assistant.result["verified"] == 39 and not assistant.ack.get(),
                  "Wrong recheck result or stale consent")
            print("The GUI verified 39/39 after a real app-server restart.")

            test.consent()
            check(test.enabled(assistant.undo), "Undo unavailable after recheck and confirmation")
            ui.messagebox.askyesno.return_value = True
            run("undo", lambda: assistant.run("undo"))
            check(assistant.phase == "reverted", "GUI failed to confirm undo")
            x.check_after(restored=False)
            print("Undo survived restart. Both controls and all 41 files were unchanged.")
        finally:
            test.doCleanups()


if __name__ == "__main__":
    exercise()
