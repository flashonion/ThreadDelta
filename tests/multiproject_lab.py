"""Rehearse local outcomes from Codex #67678 and #70776 with a real app-server.

All chats and Desktop records are synthetic. The second case combines the
reported Mac counts with a same-name folder pair in one disposable profile.
Neither test performs cloud deletion, multi-device sync or sign-in.
"""
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import uuid

from codex_sandbox import _fake_rollout, _server
from recovery_lab import _check, _read_chat, _standalone
import project_snapshot as ps
import recovery as core
import recovery_audit as audit
import recovery_health as health
import recovery_review as review
import recovery_store as store


SCENARIOS = (
    ((120, 33, 23) + (6,) * 18 + (5, 5), False),
    ((62, 16, 43) + (3,) * 33, True),
)


def _fixture(home, folders, groups, original, native):
    """Register the unaffected projects and the detached IDs in Desktop."""
    projects, links = {}, {}
    for i, key in enumerate(original):
        projects[key] = dict(id=key, name=folders[i].name, rootPaths=[str(folders[i])])
        links.update({tid: dict(projectKind="local", projectId=key) for tid in groups[i]})
    earlier = home.parent / "before.json"
    earlier.write_text(json.dumps({ps.PROJECTS: projects, ps.ASSIGNMENTS: links}), encoding="utf-8")
    free = [tid for g in groups[:3] for tid in g]
    for key in original[:3]:
        del projects[key]
    for tid in free:
        del links[tid]
    state = {
        ps.PROJECTS: projects, ps.ASSIGNMENTS: links, ps.PROJECTLESS: free,
        ps.MAPPING: {"local:" + str(home): dict(zip(original[3:], native[3:]))},
        "project-order": original[3:],
    }
    with closing(sqlite3.connect(home / store.DESKTOP)) as db, db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA user_version=1")
        db.execute("CREATE TABLE settings(scope TEXT, key TEXT, value TEXT, PRIMARY KEY(scope,key)) WITHOUT ROWID")
        db.executemany("INSERT INTO settings VALUES('global',?,?)", [(k, json.dumps(v)) for k, v in state.items()])
    return earlier


def _files(home):
    return [(path.stat().st_mtime_ns, path.read_bytes())
            for path in (home / store.SERVER, home / store.DESKTOP)]


def _health(home, baseline, groups, *, lost=(), moved=()):
    """Match every finding to the known fixture IDs, including the unaffected groups."""
    before = _files(home)
    report = health.scan(home, baseline)
    _check(_files(home) == before, "Health scan changed a database")
    summary = report["summary"]
    expected = {tid: code for code, indices in (("lost", lost), ("moved", moved))
                for i in indices for tid in groups[i]}
    actual = [(row["id"], row["code"]) for row in report["findings"] if row["id"]]
    _check(sorted(actual) == sorted(expected.items()), "Unexpected per-chat health findings")
    total = sum(map(len, groups))
    _check(summary["expected"] == total and summary["affected"] == len(expected)
           and summary["unchanged"] == total - len(expected), "Wrong health comparison totals")
    for code, indices in (("lost", lost), ("moved", moved)):
        _check(summary["counts"].get(code, 0) == sum(len(groups[i]) for i in indices), "Wrong health category count")
    return report


def _run(base, binary, sizes, same_name):
    total, restored_count, controls = sum(sizes), sum(sizes[:3]), sum(sizes[3:])
    undone_count = sizes[1]
    home = base / ".codex"
    folders = [base / f"repo-{i:02}" for i in range(len(sizes))]
    if same_name:
        folders[0] = base / "Atlas"
        folders[3] = base / "Documents" / "ChatGPT" / "Atlas"
    for folder in [home, base / "tmp", *folders]:
        folder.mkdir(parents=True)
    groups = [[str(uuid.uuid4()) for _ in range(n)] for n in sizes]
    original = [str(uuid.uuid4()) for _ in groups]
    files = [_fake_rollout(base, tid, root) for root, group in zip(folders, groups) for tid in group]
    transcripts = {path: path.read_bytes() for path in files}

    with _server(binary, base, folders[0]) as rpc:
        native = [rpc("project/create", name=root.name, roots=[dict(path=str(root))],
                      idempotencyKey=key)["project"]["id"] for key, root in zip(original, folders)]
        rpc("thread/list", limit=100)
        for server, group in zip(native, groups):
            for tid in group:
                rpc("thread/metadata/update", threadId=tid, projectId=server)
        # Only remove projects created in this temporary process.
        for server in native[:3]:
            rpc("project/delete", projectId=server)
    _standalone(home / store.SERVER)
    earlier = _fixture(home, folders, groups, original, native)
    before = _health(home, earlier, groups, lost=(0, 1, 2))
    missing = [row for row in before["findings"] if row["code"] == "project_missing"]
    _check(before["summary"]["counts"]["project_missing"] == 3 and
           {tuple(row["roots"]) for row in missing} == {(str(p),) for p in folders[:3]},
           "Expected exactly the three missing project folders")
    desktop, server = original[:], native[:]
    batches = []
    for i in range(3):
        candidates = core.scan(home, earlier, rebuild=True)
        options = {entry["original"]["id"]: entry for entry in candidates}
        _check(set(options) == set(original[i:3]), "Unexpected project offered for rebuild")
        item = options[original[i]]
        _check({r["id"] for r in item["entries"]} == set(groups[i]) and
               all(r["evidence"] == "prior" for r in item["entries"]), "Wrong membership preview")
        plan = review.make_plan(item, groups[i])
        choice, = core.preview(home, plan)
        desktop[i], server[i] = choice["target"], choice["server"]
        _check(desktop[i] not in original and server[i] not in native, "Retired ID reused")
        receipt = core.apply(home, plan, desktop[i], choice["token"])
        _check(receipt["changed"] == receipt["verified"] == sizes[i], "Wrong restored count")
        batches.append(receipt["folder"])

    def restart(undone=None):
        with _server(binary, base, folders[0]) as rpc:
            # The default first page holds only 25 projects on some CLI versions.
            listing = rpc("project/list")
            registered = {row["id"] for row in listing["data"]}
            while listing.get("nextCursor"):
                listing = rpc("project/list", cursor=listing["nextCursor"])
                page = {row["id"] for row in listing["data"]}
                _check(page and not page.intersection(registered), "Unexpected repeated project page")
                registered.update(page)
            _check(registered == set(server) and len(registered) == len(sizes), "Unexpected server project list")
            for i, group in enumerate(groups):
                for tid in group:
                    _read_chat(rpc, tid, None if i == undone else server[i])
        _standalone(home / store.SERVER)
        inventory = core.members(home)
        _check(inventory["paired"] == len(sizes) and not inventory["pending"], "Project catalog disagreement")
        by_root = {p["roots"][0]: p["rows"] for p in inventory["projects"] if p["kind"] == "paired"}
        free, = [p for p in inventory["projects"] if p["kind"] == "unassigned"]
        _check({r["id"] for r in free["rows"]} == (set() if undone is None else set(groups[undone])),
               "Wrong projectless chat list")
        for i, folder in enumerate(folders):
            expected = set() if i == undone else set(groups[i])
            _check({r["id"]: r["status"] for r in by_root[str(folder)]} == dict.fromkeys(expected, "both"),
                   "The ID-free inventory disagrees with the server")
        print(f"Member browser matched {len(sizes)} projects and {total} records after restart.")
        choices = {item["target"]: item for item in audit.targets(home)}
        _check(set(choices) == set(desktop), "Unexpected Desktop project list")
        for i, key in enumerate(desktop):
            result = audit.check(home, key, server[i], [str(folders[i])], "\n".join(groups[i]))
            status = "detached" if i == undone else "verified"
            _check(result["counts"][status] == sizes[i] and not result["extras"], "Wrong local memberships")
        for i, batch in enumerate(batches):
            expected = "reverted" if i == undone else "restored"
            _check(core.verify(home, batch)["status"] == expected, "Wrong batch state")
        _check(all(p.read_bytes() == data for p, data in transcripts.items()), "A transcript changed")

    restart()
    _health(home, earlier, groups, moved=(0, 1, 2))
    restored = base / "after-restore.json"
    unchanged = _files(home)
    health.save(home, restored)
    _check(_files(home) == unchanged, "Baseline save changed a database")
    snapshot = restored.read_bytes()
    saved = ps.decode(snapshot)
    _check(saved["format"] == "ThreadDelta/projects-1" and len(saved["server"]["threads"]) == total
           and all("title" not in row for row in saved["server"]["threads"]),
           "Wrong saved baseline format or unexpected private titles")
    fresh = _health(home, restored, groups)
    reminders = fresh["findings"]
    if same_name:
        _check(len(reminders) == 1 and reminders[0]["code"] == "name_collision"
               and not reminders[0]["id"] and fresh["summary"]["affected"] == 0,
               "Expected one name reminder without flagged chats")
        warning = reminders[0]
        _check({str(folders[0]), str(folders[3])} ==
               {*warning["roots"], warning["other"].split("  ·  ")[-1]},
               "Missing or incorrect folder in same-name warning")
        _check(health.scan(home)["findings"] == reminders, "Warning requires an earlier snapshot")
        print("Health check: two same-name folders, one reminder and zero flagged chats.")
    else:
        _check(not reminders, "Fresh baseline disagrees with restored profile")
    print(f"Multi-project restart: {restored_count}/{restored_count} reassigned, "
          f"{controls}/{controls} controls intact, {total} bodies read.")
    core.undo(home, batches[1])
    restart(undone=1)
    _health(home, earlier, groups, lost=(1,), moved=(0, 2))
    after = _health(home, restored, groups, lost=(1,))
    _check([r for r in after["findings"] if not r["id"]] == reminders and restored.read_bytes() == snapshot,
           "Unexpected changes since the restored baseline")
    print(f"Health check: {restored_count} lost, then {restored_count} moved. Saved baseline isolated "
          f"{undone_count} lost and {total - undone_count} unchanged after undo.")
    print(f"Multi-project undo: {undone_count} detached, {restored_count - undone_count} other restored "
          f"and {controls} control memberships intact, {total} bodies read.")


def exercise():
    if sys.platform == "win32":
        binary = str(Path(os.environ["RUNNER_TEMP"]) / "td-codex.exe")
    elif sys.platform == "linux":
        binary = shutil.which("codex") or "/opt/codex/bin/codex"
    else:
        raise RuntimeError("Use the Linux sandbox or hosted Windows workflow")
    for sizes, same_name in SCENARIOS:
        with tempfile.TemporaryDirectory(prefix="td-multi-") as folder:
            _run(Path(folder).resolve(), binary, sizes, same_name)


if __name__ == "__main__":
    exercise()
