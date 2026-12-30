"""Inspect an offline profile on request. Return counts and next steps, never titles or IDs."""
from contextlib import contextmanager
from pathlib import Path

import project_snapshot as ps
import recovery_home as locator
import recovery_store as store
import recovery_rebuild as rebuild
import recovery_review as review
from recovery_store import require, RecoveryError


@contextmanager
def _inspect_databases(home):
    # immutable avoids creating WAL sidecars even when none exist yet. Only use
    # it with closed, checkpointed databases and verify both file states on exit.
    server, desk = home / store.SERVER, home / store.DESKTOP
    store.check_windows_handles(home)
    with ps.offline_db(desk), ps.offline_db(server) as db:
        db.execute("ATTACH DATABASE ? AS desk", (desk.as_uri() + "?mode=ro&immutable=1",))
        require(db.execute("PRAGMA desk.user_version").fetchone()[0] == 1,
                "Expected Desktop settings database version 1. Use read-only checks on other versions.")
        store.table(db, "desk", "settings", ("scope", "key", "value"))
        store.table(db, "main", "projects", ("id", "name", "metadata"))
        store.table(db, "main", "project_roots", ("project_id", "path", "position"))
        for schema in ("main", "desk"):
            require(db.execute(f"PRAGMA {schema}.quick_check(1)").fetchone()[0] == "ok",
                    "Database check failed. Use an independent backup.")
        yield db
    store.check_windows_handles(home)


def check(home):
    home = Path(home)
    require(locator.eligible_folder(home), "Select a local Codex home without linked directories.")
    require((home / store.DESKTOP).is_file(), "Missing .codex-global-state.sqlite. Select your Desktop profile.")
    require((home / store.SERVER).is_file(), "Missing state_5.sqlite. Both databases must be together.")
    home = store.profile(home)
    with _inspect_databases(home) as db:
        data = store.settings(db, [])
        free = set(data[ps.PROJECTLESS])
        rows, blocked = review._current(db, home, data, free, False)
        candidates = sum(tid not in blocked and row["project_id"] is None and
                         data.get(ps.ASSIGNMENTS, {}).get(tid) is None for tid, row in rows.items())
        try:
            count = len(review._targets(db, home, data))
        except RecoveryError:
            count = 0
        try:
            rebuild.schema(db)
            rebuild._host(data, home)
            supported = True
        except RecoveryError:
            supported = False
        columns = store.table(db, "main", "threads", ())
        return dict(markers=len(free), candidates=candidates, targets=count,
                    rebuild=supported, fileCheck="rollout_path" in columns)


def describe(result, tr):
    """Explain an inspection without claiming that any chat is recoverable."""
    n, m, t = result["candidates"], result["markers"], result["targets"]
    lines = [
        tr("两份数据库均可读取，基础检查通过。", "Both databases passed the basic read checks."),
        tr(f"未归属标记 {m} 条，初筛可核对 {n} 条。", f"{m} unassigned markers, {n} chats available for review."),
        tr(f"可供核对的本地项目 {t} 个。", f"{t} eligible local destinations."),
    ]
    if not result["fileCheck"]:
        lines.append(tr("此版本未提供聊天文件路径，需自行确认文件存在。",
                        "This version has no transcript paths. Check the files manually."))
    if not n:
        lines.append(tr("暂未发现符合条件的会话。请核对数据目录、原始文件和项目归属。",
                        "No eligible chats found. Check your profile, files and project memberships."))
    elif not t and not result["rebuild"]:
        lines.append(tr("此配置暂不支持直接重建。请先在 Codex 里为原目录新建本地项目，退出后再检查。",
                        "Create a local project in Codex for the original folders, then quit and check again."))
    else:
        if t:
            lines.append(tr("项目还在时，选择「从旧记录找回」。没有旧记录时，可选择「核对目录线索」，逐条确认原归属。",
                            "For an existing destination, use Find from backup. Without earlier records, use Review folder clues and confirm each membership."))
        if result["rebuild"]:
            lines.append(tr("项目已消失且原目录还在时，选择「重建消失的项目」。",
                            "If the project is gone and its folders remain, try Rebuild missing project."))
        lines.append(tr("实际可恢复数量以核实会话并确认目标项目后的预览为准。",
                        "Confirm the intended chats and destination in the preview to determine the actual batch."))
    return "\n\n".join(lines)
