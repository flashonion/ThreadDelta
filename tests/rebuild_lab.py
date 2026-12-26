"""Rebuild an absent local project in an isolated Codex CLI home.

Uses the app-server and sandbox prerequisites from recovery_lab.py. All chats,
Desktop settings and the retired cloud reference are synthetic. The test takes
no paths and never launches the Windows client.
"""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import uuid

from codex_sandbox import _check as _check_server, _server
from recovery_lab import _check, _standalone, lab
import project_snapshot as ps
import recovery as core
import recovery_review as review


def _remove_fixture_target(x):
    # Remove only the extra project created by recovery_lab in the same temporary home.
    with _server(x.binary, x.home.parent, x.repo) as rpc:
        _check_server(rpc, [], x.ids + x.controls, x.server_id)
        rpc("project/delete", projectId=x.server_id)
        _check_server(rpc, [], x.ids + x.controls, None)
    _standalone(x.server)
    empty = {ps.PROJECTS: {}, ps.MAPPING: {"local:" + str(x.home): {}}, "project-order": []}
    with closing(sqlite3.connect(x.desktop)) as db, db:
        for key, value in empty.items():
            result = db.execute("UPDATE settings SET value=? WHERE scope='global' AND key=?",
                                (json.dumps(value), key))
            _check(result.rowcount == 1, "Missing Desktop fixture key")
    _standalone(x.desktop)


def _keys(x):
    with ps.offline_db(x.server) as db:
        return {tuple(r) for r in db.execute("SELECT * FROM project_idempotency_keys")}


def _unrelated(x):
    return [r for r in x._sentinels() if r[0] != "global" or
            r[1] not in (ps.PROJECTS, ps.MAPPING, "project-order")]


def _restart(x, preview, restored):
    target, sid = preview["target"], preview["server"]
    members = x.ids if restored else []
    free = x.controls if restored else x.ids + x.controls
    with _server(x.binary, x.home.parent, x.repo) as rpc:
        # This helper reads both project/list and thread/list and checks exact IDs.
        _check_server(rpc, members, free, sid)
        project = rpc("project/read", projectId=sid)["project"]
        _check(project["id"] == sid and project["name"] == preview["name"]
               and len(project["roots"]) == 1 and Path(project["roots"][0]["path"]).samefile(x.repo)
               and not project["metadata"],
               "Expected a fresh unlinked project for the original folder")
        for tid in x.ids + x.controls:
            thread = rpc("thread/read", threadId=tid, includeTurns=False)["thread"]
            expected = sid if tid in members else None
            _check(thread["id"] == tid and thread["projectId"] == expected,
                   "Wrong thread association after restarting the server")
    _standalone(x.server)
    _standalone(x.desktop)
    with ps.offline_db(x.desktop) as db:
        desk = {k: json.loads(v) for k, v in db.execute(
            "SELECT key, value FROM settings WHERE scope='global'")}
    _check(desk["project-order"] == [target] and list(desk[ps.PROJECTS]) == [target],
           "Duplicate or missing Desktop project")
    _check(desk[ps.MAPPING] == {"local:" + str(x.home): {target: sid}}, "Wrong project ID mapping")
    item = desk[ps.PROJECTS][target]
    _check(item["id"] == target and item["name"] == preview["name"]
           and item["rootPaths"] == [str(x.repo)] and not set(ps.BACKINGS).intersection(item),
           "Old cloud reference or incorrect project registration")
    _check(desk[ps.ASSIGNMENTS] == {k: dict(projectKind="local", projectId=target) for k in members}
           and sorted(desk[ps.PROJECTLESS]) == sorted(free), "Desktop and server assignments differ")
    _check(set((x.home / "sessions").rglob("*.jsonl")) == set(x.originals)
           and all(p.read_bytes() == data for p, data in x.originals.items()),
           "A transcript changed or disappeared")


def exercise():
    with lab() as x:
        _remove_fixture_target(x)
        initial = ps.snapshot(x.home)
        records, projects, roots = x._protected_metadata()
        settings, keys = _unrelated(x), _keys(x)
        _check(not projects and not roots and not initial["desktop"][ps.PROJECTS],
               "Both stores must start without a destination")

        old = x.home.parent / ".codex-global-state.json.bak"
        historical = x.ids[:20] + [str(uuid.uuid4())]
        previous = str(uuid.uuid4())
        old.write_text(json.dumps({
            ps.PROJECTS: {previous: dict(id=previous, name="Original", rootPaths=[str(x.repo)],
                                        chatGptBacking=dict(id="retired-test-link"))},
            ps.ASSIGNMENTS: {k: dict(projectKind="local", projectId=previous) for k in historical},
        }), encoding="utf-8")
        choice, = core.scan(x.home, old, rebuild=True)
        _check(choice["missing"] == 1 and {e["id"]: e["evidence"] for e in choice["entries"]} ==
               {k: "prior" if k in historical else "hint" for k in x.ids}, "Unexpected reconstruction")
        print("20 previous memberships, 19 reviewed folder hints and one absent historical ID.")
        plan = review.make_plan(choice, x.ids)
        preview, = core.preview(x.home, plan)
        _check(preview["rebuild"] and preview["pending"] == 39 and preview["target"] not in (previous, x.target)
               and preview["server"] not in {row[1] for row in keys}, "Reused a retired project ID")
        _check(ps.snapshot(x.home) == initial, "The preview changed the profile")
        result = core.apply(x.home, plan, preview["target"], preview["token"])
        folder = Path(result["folder"])
        _check(result["verified"] == result["changed"] == 39 and ps.snapshot(folder) == initial,
               "Wrong restore count or incomplete pre-rebuild backup")
        _restart(x, preview, True)
        _check(core.verify(x.home, folder)["verified"] == 39, "Wrong memberships after restart")
        rebuilt = x._protected_metadata()
        rebuilt_keys = _keys(x)
        _check(rebuilt[0] == records and _unrelated(x) == settings and keys <= rebuilt_keys,
               "Unexpected changes outside the project and memberships")
        _check([r[:2] for r in rebuilt_keys - keys] == [(preview["target"], preview["server"])],
               "The project creation key is missing or not unique")
        print("Real app-server retained the new local project and 39/39 memberships.")

        _check(core.undo(x.home, folder)["status"] == "reverted", "Could not undo the batch")
        _restart(x, preview, False)
        try:
            core.scan(x.home, old, rebuild=True)
        except core.RecoveryError as exc:
            _check("already registered" in str(exc), "Unexpected rescan failure")
        else:
            raise AssertionError("Rebuild offered a duplicate for an existing project")
        existing, = core.scan(x.home, old)
        _check(existing["target"] == preview["target"] and existing["server"] == preview["server"],
               "The existing project is no longer reusable")
        _check(x._protected_metadata() == rebuilt and _keys(x) == rebuilt_keys and _unrelated(x) == settings,
               "Undo or a repeated scan changed the registration or unrelated records")
        _check(ps.snapshot(folder) == initial, "Undo changed the original backup")
        print("Undo retained the project. Both controls, 41 transcripts and unrelated metadata stayed intact.")


if __name__ == "__main__":
    exercise()
