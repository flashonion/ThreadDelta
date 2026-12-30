"""Exercise a retained project identity and safe fresh-project recovery.

The report that motivated this test described 11 formerly assigned chats and
surviving Desktop and server identity records. Everything here is disposable.
The CLI performs local project deletion, not cloud retirement. If that CLI
version removes the creation key, the lab seeds the reported retained-key shape
in the test database explicitly. No old ID or cloud registration is restored.
"""
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import uuid

from codex_sandbox import _check as check_server, _fake_rollout, _server
from recovery_lab import _check as check, _read_chat, _standalone
import project_snapshot as ps
import recovery as core
import recovery_audit as audit
import recovery_health as health
import recovery_review as review
import recovery_store as store


def exercise(base, binary):
    home, repo, other = base / ".codex", base / "repository", base / "other"
    for folder in (home, repo, other, base / "tmp"):
        folder.mkdir()
    ids = [str(uuid.uuid4()) for _ in range(11)]
    controls = [str(uuid.uuid4()) for _ in range(2)]
    files = {p: p.read_bytes() for p in
             [_fake_rollout(base, tid, repo) for tid in ids + controls[:1]] +
             [_fake_rollout(base, controls[1], other)]}
    legacy = str(uuid.uuid4())
    with _server(binary, base, repo) as rpc:
        original = rpc("project/create", name="Original", roots=[{"path": str(repo)}],
                       idempotencyKey=legacy)["project"]["id"]
        rpc("thread/list", limit=100)
        for tid in ids:
            rpc("thread/metadata/update", projectId=original, threadId=tid)
        check_server(rpc, ids, controls, original)
        rpc("project/delete", projectId=original)
        check_server(rpc, [], ids + controls, None)
    server, desktop = home / store.SERVER, home / store.DESKTOP
    _standalone(server)

    with closing(sqlite3.connect(server)) as db, db:
        rows = db.execute("SELECT key,project_id FROM project_idempotency_keys WHERE key=? OR project_id=?",
                          (legacy, original)).fetchall()
        if not rows:
            # Replicate the published evidence shape only in our isolated fixture.
            db.execute("INSERT INTO project_idempotency_keys(key,project_id,created_at_ms) VALUES(?,?,1)",
                       (legacy, original))
            print("CLI deletion pruned the creation key; seeded a synthetic retained key.")
        else:
            check(rows == [(legacy, original)], "Unexpected retained key in CLI lab")
            print("CLI deletion preserved the exact creation key.")
    _standalone(server)
    mapping = {"local:" + str(home): {legacy: original}}
    state = {ps.PROJECTS: {}, ps.MAPPING: mapping, ps.ASSIGNMENTS: {},
             ps.PROJECTLESS: ids + controls, "project-order": [], "unrelated": {"keep": True}}
    with closing(sqlite3.connect(desktop)) as db, db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA user_version=1")
        db.execute("CREATE TABLE settings(scope TEXT,key TEXT,value TEXT, PRIMARY KEY(scope,key)) WITHOUT ROWID")
        db.executemany("INSERT INTO settings VALUES('global',?,?)",
                       [(k, store.encode(v)) for k, v in state.items()])
    _standalone(desktop)
    provision = home / "project-chatgpt-provisioning"
    provision.mkdir()
    for filename in ("one.json", "two.json"):
        (provision / filename).write_text(store.encode(dict(localProjectId=legacy, state="retired",
                                                           projectId="synthetic-cloud")), encoding="utf-8")
    earlier = base / "earlier.json"
    earlier.write_text(store.encode({
        ps.PROJECTS: {legacy: dict(id=legacy, name="Original", rootPaths=[str(repo)])},
        ps.MAPPING: mapping, ps.ASSIGNMENTS: {tid: dict(projectKind="local", projectId=legacy) for tid in ids}
    }), encoding="utf-8")

    def stable():
        return {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in (server, desktop, *provision.iterdir())}

    before = stable()
    current = health.scan(home)
    check(current["summary"]["counts"] == {"retained_identity_retired": 1} and
          current["summary"]["affected"] == 0, "Retained identity was misclassified")
    comparison = health.scan(home, earlier)
    check(comparison["summary"]["counts"] == {"project_missing": 1, "lost": 11, "retained_identity_retired": 1}
          and {r["id"] for r in comparison["findings"] if r["id"]} == set(ids), "Earlier list did not identify the 11 losses")
    check(stable() == before, "Health check changed the profile")
    print("Corroborated one old identity without assigning any chat; earlier records identified 11 losses.")

    proposed, = core.scan(home, earlier, rebuild=True)
    plan = review.make_plan(proposed, ids)
    choice, = core.preview(home, plan)
    check(choice["target"] != legacy and choice["server"] != original and choice["pending"] == 11,
          "Expected reviewed memberships in a fresh local project")
    result = core.apply(home, plan, choice["target"], choice["token"])
    batch = Path(result["folder"])
    check(result["verified"] == 11 and ps.snapshot(batch)["desktop"][ps.MAPPING] == ps.desktop_data(state)[ps.MAPPING],
          "Backup or restore failed")

    def verify(restored):
        with _server(binary, base, repo) as rpc:
            members = ids if restored else []
            check_server(rpc, members, controls if restored else ids + controls, choice["server"])
            for tid in ids + controls:
                _read_chat(rpc, tid, choice["server"] if tid in members else None)
        _standalone(server)
        _standalone(desktop)
        target, = audit.targets(home)
        result = audit.check(home, target["target"], target["server"], target["roots"], "\n".join(ids))
        check(result["counts"]["verified" if restored else "detached"] == 11 and result["extras"] == 0,
              "Independent audit disagrees")
        with ps.offline_db(server) as db:
            row = db.execute("SELECT project_id FROM project_idempotency_keys WHERE key=?", (legacy,)).fetchone()
            check(row is not None and row[0] == original, "Prior server identity changed")
        with ps.offline_db(desktop) as db:
            raw = {k: ps.decode(v) for k, v in db.execute("SELECT key,value FROM settings WHERE scope='global'")}
            check(raw[ps.MAPPING]["local:" + str(home)][legacy] == original and raw["unrelated"] == state["unrelated"],
                  "Prior Desktop identity or unrelated setting changed")
        check(all(p.read_bytes() == data for p, data in files.items()), "A transcript changed")
        check(health.scan(home)["summary"]["counts"] == {"retained_identity_retired": 1},
              "Fresh registration hid the old identity clue")

    verify(True)
    check(core.verify(home, batch)["verified"] == 11, "Batch did not survive restart")
    check(core.undo(home, batch)["status"] == "reverted", "Undo failed")
    verify(False)
    print("Fresh local project: 11/11 restored and verified after restart; undo verified after a second restart.")
    print("Original identity references, two controls and 13 transcript files remained intact.")


if __name__ == "__main__":
    if sys.platform != "linux":
        raise SystemExit("This lab requires Linux and libseccomp.")
    binary = shutil.which("codex") or "/opt/codex/bin/codex"
    with tempfile.TemporaryDirectory(prefix="td-retained-") as temp:
        exercise(Path(temp).resolve(), binary)
