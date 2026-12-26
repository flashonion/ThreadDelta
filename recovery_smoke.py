"""Exercise the frozen program with Tk and two temporary databases only."""
import os
import time
import tkinter as tk

import project_snapshot as ps
import recovery
import recovery_audit as audit
from recovery_demo import sample_profile
from recovery_home import detect_home
from recovery_picker import Picker
from recovery_members_ui import MembersDialog
from recovery_health_ui import HealthDialog
from recovery_store import require


def exercise(assistant):
    # Keep one interpreter on the GUI thread until all workers have exited.
    parent = tk.Tk()
    parent.withdraw()
    try:
        for missing in (False, True):
            _exercise(parent, assistant, missing)
    finally:
        parent.destroy()


def _exercise(parent, assistant, missing):
    with sample_profile(missing=missing) as (home, _, old, chosen, controls):
        # Limit discovery to this process's disposable home.
        saved = {k: os.environ.get(k) for k in ("CODEX_HOME", "CODEX_SQLITE_HOME")}
        try:
            for name in saved:
                os.environ[name] = str(home)
            found = detect_home()
            require(found == home, "The disposable home was not detected.")
        finally:
            for name, previous in saved.items():
                if previous is None:
                    del os.environ[name]
                else:
                    os.environ[name] = previous

        errors = []
        root = tk.Toplevel(parent)
        root.withdraw()
        parent.report_callback_exception = lambda *args: errors.append(args)
        app = assistant(root, recovery, home=found)

        def wait():
            deadline = time.monotonic() + 20
            while app.busy and not errors and time.monotonic() < deadline:
                root.update()
                time.sleep(0.01)
            require(not errors and not app.busy and not app.error, "Tk or worker failure.")

        try:
            before = ps.snapshot(home)
            readiness = recovery.check_profile(home)
            require(readiness["candidates"] == 41 and readiness["targets"] == int(not missing)
                    and readiness["rebuild"], "Wrong compatibility result.")
            if not missing:
                manual = Picker(root, app.tr, recovery.scan(home), True)
                manual.paste.insert("1.0", chosen[0])
                root.update()
                manual.preview.invoke()
                require(manual.result and len(manual.result[0]["entries"]) == 1, "ID input failed.")
            app.switch_language()
            picker = Picker(root, app.tr, recovery.scan(home, old, rebuild=missing))
            root.update()
            require(len(picker.entries) == 39 and not picker.selected, "Wrong initial selection.")
            picker.priors.invoke()
            require(picker.selected == set(chosen[:21]), "Unexpected inclusion of folder hints.")
            picker.query.set(chosen[-1])
            require(picker.visible == [chosen[-1]], "Search failed.")
            picker.query.set("")
            for key in chosen[21:]:
                picker.toggle(key)
            picker.preview.invoke()
            app.rebuild_review = missing
            app.selection = picker.result
            require(app.selection and app.paths["home"] == home, "Review did not return a batch.")
            app.run("preview")
            wait()
            require(app.creating == missing)
            require(app.choice["pending"] == 39 and app.primary.instate(["disabled"]))
            app.confirm.invoke()
            app.primary.invoke()
            wait()
            require(app.history and app.result["verified"] == 39)
            earlier = home.parent / "healthy.json"
            recovery.save_baseline(home, earlier)
            require(not recovery.health(home, earlier)["findings"], "Fresh project snapshot disagrees.")
            browser = MembersDialog(root, app.tr, home, recovery.members(home))
            browser.projects.current(0)
            browser.change()
            require(set(browser.tree.get_children()) == set(chosen), "Project member list mismatch.")
            browser.query.set(chosen[-1])
            require(browser.tree.get_children() == (chosen[-1],), "Member search failed.")
            browser.close()
            dest, = recovery.audit_targets(home)
            for ids, count in [(chosen, 39), (chosen[:-1] + controls[:1], 38)]:
                report = audit.check(home, dest["target"], dest["server"], dest["roots"], "\n".join(ids))
                require(report["total"] == 39 and report["counts"]["verified"] == count
                        and report["counts"]["detached"] == report["extras"] == 39 - count,
                        "Independent ID check failed.")
            require(ps.snapshot(home)["desktop"][ps.PROJECTLESS] == controls)
            require(recovery.latest_batch(home) == app.paths["folder"])
            app.confirm.invoke()
            app.primary.invoke()
            wait()
            require(app.checked and app.result["verified"] == 39)
            require(recovery.undo(home, recovery.latest_batch(home))["changed"] == 39)
            comparison = recovery.health(home, earlier)
            require(comparison["summary"]["counts"] == {"lost": 39})
            view = HealthDialog(root, app.tr, comparison)
            view.query.set(chosen[-1])
            require(len(view.tree.get_children()) == 1, "Health result filter failed.")
            view.close()
            if missing:
                final = ps.snapshot(home)
                require(app.result["rebuild"] and final["server"]["threads"] == before["server"]["threads"])
                require(len(final["desktop"][ps.PROJECTS]) == len(final["server"]["projects"]) == 1)
                require(not final["desktop"][ps.ASSIGNMENTS])
            else:
                require(ps.snapshot(home) == before, "Undo mismatch.")
        finally:
            app.pool.shutdown(wait=True)
            root.destroy()
