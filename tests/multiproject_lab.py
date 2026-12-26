"""Replay the distribution of Codex #67678 using only disposable projects.

The CLI supplies the local server. Desktop records and all 294 chats are
synthetic. The test models the outcome of the loss, not its cloud trigger.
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
import recovery_review as review
import recovery_store as store


SIZES = (120, 33, 23) + (6,) * 18 + (5, 5)


def _fixture(home, folders, groups, original, native):
    """Register the twenty unaffected projects and the detached IDs in Desktop."""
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


def _run(base, binary):
    home = base / ".codex"
    folders = [base / f"repo-{i:02}" for i in range(len(SIZES))]
    for folder in [home, base / "tmp", *folders]:
        folder.mkdir()
    groups = [[str(uuid.uuid4()) for _ in range(n)] for n in SIZES]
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
        _check(receipt["changed"] == receipt["verified"] == SIZES[i], "Wrong restored count")
        batches.append(receipt["folder"])

    def restart(undone=None):
        with _server(binary, base, folders[0]) as rpc:
            registered = {row["id"] for row in rpc("project/list")["data"]}
            _check(registered == set(server) and len(registered) == 23, "Unexpected server project list")
            for i, group in enumerate(groups):
                for tid in group:
                    _read_chat(rpc, tid, None if i == undone else server[i])
        _standalone(home / store.SERVER)
        inventory = core.members(home)
        _check(inventory["paired"] == 23 and not inventory["pending"], "Project catalog disagreement")
        by_root = {p["roots"][0]: p["rows"] for p in inventory["projects"] if p["kind"] == "paired"}
        free, = [p for p in inventory["projects"] if p["kind"] == "unassigned"]
        _check({r["id"] for r in free["rows"]} == (set() if undone is None else set(groups[undone])),
               "Wrong projectless chat list")
        for i, folder in enumerate(folders):
            expected = set() if i == undone else set(groups[i])
            _check({r["id"]: r["status"] for r in by_root[str(folder)]} == dict.fromkeys(expected, "both"),
                   "The ID-free inventory disagrees with the server")
        print("Member browser matched 23 projects and 294 records after restart.")
        choices = {item["target"]: item for item in audit.targets(home)}
        _check(set(choices) == set(desktop), "Unexpected Desktop project list")
        for i, key in enumerate(desktop):
            result = audit.check(home, key, server[i], [str(folders[i])], "\n".join(groups[i]))
            status = "detached" if i == undone else "verified"
            _check(result["counts"][status] == SIZES[i] and not result["extras"], "Wrong local memberships")
        for i, batch in enumerate(batches):
            expected = "reverted" if i == undone else "restored"
            _check(core.verify(home, batch)["status"] == expected, "Wrong batch state")
        _check(all(p.read_bytes() == data for p, data in transcripts.items()), "A transcript changed")

    restart()
    print("Multi-project restart: 176/176 reassigned, 118/118 controls intact, 294 bodies read.")
    core.undo(home, batches[1])
    restart(undone=1)
    print("Multi-project undo: 33 detached, 143 other restored and 118 control memberships intact, 294 bodies read.")


def exercise():
    if sys.platform == "win32":
        binary = str(Path(os.environ["RUNNER_TEMP"]) / "td-codex.exe")
    elif sys.platform == "linux":
        binary = shutil.which("codex") or "/opt/codex/bin/codex"
    else:
        raise RuntimeError("Use the Linux sandbox or hosted Windows workflow")
    with tempfile.TemporaryDirectory(prefix="td-multi-") as folder:
        _run(Path(folder).resolve(), binary)


if __name__ == "__main__":
    exercise()
