"""Check an independent chat inventory against both closed Codex stores."""
from pathlib import Path

import project_snapshot as ps
import recovery as core
import recovery_check
import recovery_home as locator
import recovery_review as review
import recovery_store as store
from recovery_store import require

STATUSES = ("verified", "detached", "missing", "wrong_project", "conflict", "unavailable", "blocked")


def _profile(home):
    home = Path(home)
    require(locator.eligible_folder(home), "Select a local Codex home without linked directories.")
    return store.profile(home)


def _catalog(db, home, data):
    # SQLite schemas can use case-insensitive comparisons. Require the exact
    # mapped ID and an unambiguous root order in addition to the usual checks.
    eligible = []
    for dest in review._targets(db, home, data):
        sid = dest["server"]
        if not db.execute("SELECT 1 FROM projects WHERE id COLLATE BINARY=?", (sid,)).fetchone():
            continue
        positions = db.execute("SELECT project_id, position FROM project_roots WHERE project_id=?", (sid,))
        order = {pos for key, pos in positions if key == sid and isinstance(pos, int)}
        if len(order) == len(dest["roots"]):
            eligible.append(dest)
    require(eligible, "Create an unlinked local project in Desktop for the original folders, then quit Codex.")
    return eligible


@core.public
def targets(home):
    """List active local project pairs in Desktop catalog order."""
    home = _profile(home)
    with recovery_check._inspect_databases(home) as db:
        store.thread_rows(db, [])
        return _catalog(db, home, store.settings(db, []))


def _shared_files(db, current, blocked):
    # A filename suffix alone can match two IDs. Check for competing claims
    # even from outside the user's inventory, without probing any other files.
    selected = {store.norm(row["rollout_path"]) for tid, row in current.items() if tid not in blocked}
    if not selected:
        return set()
    seen, shared = set(), set()
    for raw, in db.execute("SELECT rollout_path FROM main.threads WHERE rollout_path IS NOT NULL"):
        try:
            path = store.norm(raw)
        except (store.RecoveryError, ps.SnapshotError):
            continue
        if path in selected:
            if path in seen:
                shared.add(path)
            seen.add(path)
    return {tid for tid, row in current.items() if tid not in blocked and store.norm(row["rollout_path"]) in shared}


def _local(link):
    return (isinstance(link, dict) and link.get("projectKind") == "local"
            and link.get("hostId", "local") == "local")


def _status(tid, current, blocked, unavailable, free, assignments, pairs, target):
    if tid not in current:
        return "missing"
    if tid in unavailable:
        return "unavailable"
    link = assignments.get(tid)
    if tid in blocked or (link is not None and not _local(link)):
        return "blocked"
    server = current[tid]["project_id"]
    if link is None and server is None and tid in free:
        return "detached"
    if link is None or server is None or tid in free:
        return "conflict"
    local = link.get("projectId")
    if not isinstance(local, str) or pairs.get(local) != server:
        return "conflict"
    return "verified" if local == target else "wrong_project"


@core.public
def check(home, target, server, roots, text):
    """Audit exactly the supplied IDs. Never return unrelated IDs, titles or paths."""
    plan = review.inventory(dict(name="", roots=roots), text)
    ids = [entry["id"] for entry in plan["entries"]]
    home = _profile(home)
    with recovery_check._inspect_databases(home) as db:
        data = store.settings(db, [])
        catalog = _catalog(db, home, data)
        require(any(d["target"] == target and d["server"] == server and d["roots"] == roots
                    for d in catalog), "The selected project changed. Reload the project list and try again.")
        pairs = {d["target"]: d["server"] for d in catalog}
        unavailable = set()
        current, blocked = review._current(db, home, data, ids, False, unavailable)
        require(set(current).issubset(ids), "Unexpected or duplicate thread ID.")
        file_check = "rollout_path" in store.table(db, "main", "threads", ())
        if file_check:
            unavailable.update(_shared_files(db, current, blocked))
        assignments = data.get(ps.ASSIGNMENTS, {})
        free = set(data[ps.PROJECTLESS])
        counts = dict.fromkeys(STATUSES, 0)
        rows = []
        for tid in ids:
            status = _status(tid, current, blocked, unavailable, free, assignments, pairs, target)
            counts[status] += 1
            rows.append(dict(id=tid, status=status))

        # An extra membership in either store merits review, even if only one
        # side knows about it. A matching pair counts once.
        others = {tid for tid, link in assignments.items() if _local(link) and link.get("projectId") == target}
        others.update(ps.string(row[0]) for row in db.execute(
            "SELECT id FROM main.threads WHERE project_id COLLATE BINARY=?", (server,)))
        others.difference_update(ids)
        return dict(total=len(ids), counts=counts, extras=len(others), rows=rows, fileCheck=file_check)
