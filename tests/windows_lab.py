"""Exercise the Windows Codex app-server with an isolated, synthetic profile in CI.

Use only on a disposable GitHub-hosted Windows runner. The pinned official CLI
creates the state database. No signed-in Desktop client, model or turns are used.
"""
import json
import os
from pathlib import Path
import sys
import tempfile

from rebuild_lab import _remove_fixture_target, _restart
from recovery_lab import _check, _RecoveryLab
import project_snapshot as ps
import recovery as core
import recovery_review as review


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
        item, = core.scan(x.home, old, rebuild=True)
        _check(len(item["entries"]) == 39 and
               sum(e["evidence"] == "prior" for e in item["entries"]) == 20,
               "Unexpected recovery candidates")
        plan = review.make_plan(item, x.ids)
        choice, = core.preview(x.home, plan)
        result = core.apply(x.home, plan, choice["target"], choice["token"])
        batch = Path(result["folder"])
        _check(ps.snapshot(batch) == before, "Original backup disagrees")
        _restart(x, choice, True)
        _check(core.verify(x.home, batch)["verified"] == 39, "Rebuilt project lost members")
        core.undo(x.home, batch)
        _restart(x, choice, False)
        _check(ps.snapshot(batch) == before, "Undo modified backup")
        print("Windows app-server: 39/39 persisted in the rebuilt project. Undo survived restart.")
        print("Read all 41 threads after both restarts. Both controls and all transcripts stayed intact.")


if __name__ == "__main__":
    exercise()
