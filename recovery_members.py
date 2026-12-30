"""Read a closed local Codex profile without an ID list or a recovery batch."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import project_snapshot as ps
import recovery as core
import recovery_audit as audit
import recovery_check
import recovery_rebuild as rebuild
import recovery_store as store
from recovery_store import require


def _settings(db, home):
    # Unlike the recovery path, a report can include a server with no Desktop
    # catalog or mapping. Missing fields must never authorize a repair.
    keys = (*ps.KEYS, store.MIGRATION)
    marks = ",".join("?" for _ in keys)
    records = db.execute(f"""SELECT key, value FROM desk.settings WHERE scope='global'
        AND (key IN ({marks}) OR substr(key,1,?)=? OR substr(key,1,?)=?)""",
        (*keys, len(store.OWNER_MIGRATION), store.OWNER_MIGRATION, len(store.WORKSPACE), store.WORKSPACE))
    raw, pending, incomplete = {}, set(), False
    for key, value in records:
        if key.startswith(store.WORKSPACE):
            if ps.record(ps.decode(value)).get("pendingCoreUpdate"):
                pending.add(ps.string(key[len(store.WORKSPACE):]))
        elif key == store.MIGRATION or key.startswith(store.OWNER_MIGRATION):
            marker = store.local_mapping(ps.decode(value), home)
            pending.update(ps.strings(marker.get("pendingThreadAssignmentIds", [])))
            incomplete |= marker.get("threadAssignmentsMigrated") is False
        else:
            require(key not in raw)
            raw[key] = ps.decode(value)
    # Keep the actual host-qualified mapping private for exact matching.
    mapping = store.local_mapping(raw.get(ps.MAPPING, {}), home)
    catalog_present = ps.PROJECTS in raw
    raw.setdefault(ps.PROJECTS, {})
    data = ps.desktop_data(raw)
    return data, mapping, pending, incomplete, catalog_present


def _server_projects(db):
    roots, projects = defaultdict(list), {}
    for sid, path, pos in db.execute(
            "SELECT project_id,path,position FROM main.project_roots ORDER BY project_id,position"):
        roots[ps.string(sid)].append((pos, ps.string(path)))
    for sid, name, meta in db.execute("SELECT id,name,metadata FROM main.projects ORDER BY id"):
        require(sid not in projects)
        registered = roots.get(sid, [])
        item = ps.project(sid, name, [path for _, path in registered], ps.record(ps.decode(meta)))
        positions = {n for n, _ in registered if type(n) is int}
        if len(positions) != len(registered):
            item["ambiguous"] = True
        projects[sid] = item
    return projects


def _projects(data, mapping, server):
    projects, desktop_index, server_index = [], {}, {}
    desktop = data.get(ps.PROJECTS, {})
    # The mapping must be unique across local profiles. A matching display
    # name or even a matching folder does not identify a project.
    keys, values = Counter(), Counter()
    for pairs in data.get(ps.MAPPING, {}).values():
        keys.update(pairs.keys())
        values.update(pairs.values())

    def add(kind, item):
        group = dict(key=str(len(projects)), name=item["name"], roots=item["rootPaths"], kind=kind, rows=[])
        projects.append(group)
        return group

    for key, item in desktop.items():
        sid = mapping.get(key)
        other = server.get(sid)
        pair = (other is not None and keys[key] == values[sid] == 1
                and not other.get("ambiguous")
                and all(p.get("hostId", "local") == "local" for p in (item, other)))
        if pair:
            try:
                pair = store.roots(item["rootPaths"]) == store.roots(other["rootPaths"])
            except (store.RecoveryError, ps.SnapshotError):
                pair = False
        group = desktop_index[key] = add("paired" if pair else "desktop", item)
        if pair:
            server_index[sid] = group
    for sid, item in server.items():
        if sid not in server_index:
            server_index[sid] = add("server", item)
    free = add("unassigned", dict(name="", rootPaths=[]))
    unknown = add("unresolved", dict(name="", rootPaths=[]))
    return projects, desktop_index, server_index, free, unknown


def _threads(db, titles):
    store.thread_rows(db, [])  # Reject mixed known owners before listing any IDs.
    columns = store.table(db, "main", "threads", ())
    fields = ["id", "project_id", "cwd", "archived", "source"]
    fields += [name for name in ("attached_thread_parent_id", "thread_source") if name in columns]
    if titles and "title" in columns:
        fields.append("title")
    threads = {}
    for row in db.execute("SELECT " + ",".join(fields) + " FROM main.threads"):
        key = ps.string(row["id"])
        require(key not in threads, "Unexpected or duplicate thread ID.")
        threads[key] = dict(row)
    return threads, "title" in fields


def _classify(row, left, right, marked, blocked, unknown):
    if blocked:
        return "blocked"
    if not row:
        return "missing"
    if left is unknown or right is unknown:
        return "conflict"
    if left:
        if marked or (right and left is not right):
            return "conflict"
        return "both" if right else "desktop_only"
    if right:
        return "server_only"
    # No positive evidence on either side. Keep unmapped states distinct
    # from explicit projectless markers, just as in the independent ID audit.
    return "unassigned" if marked else "conflict"


def _active_pairs(data, desktop_index, server):
    for did, group in desktop_index.items():
        if group["kind"] != "paired":
            continue
        pair = (data[ps.PROJECTS][did], server[group["serverId"]])
        if all(not p.get("linked") and not p.get("inactive") for p in pair):
            yield did, group


def _order_hints(db, eligible):
    """Check the known project-order list without assuming actual sidebar visibility."""
    if not eligible:
        return False
    try:
        order = rebuild._order(db)
    except (ValueError, store.RecoveryError, RecursionError):
        return True
    # Older or otherwise unsupported settings may omit this field entirely.
    # Do not infer anything about the sidebar in that case.
    if order is not None:
        frequency = Counter(order)
        for did, group in eligible:
            n = frequency[did]
            if n != 1:
                group["sidebarOrder"] = "sidebar_order_missing" if not n else "sidebar_order_duplicate"
    return False


def _retained_pairs(db, data, mapping, server, catalog_present):
    """Recognize a lost registration's corroborated identity, never its members.

    Both catalogs must be present and both IDs absent. A unique current-host
    Desktop mapping must agree with a surviving server creation key. Intentional
    deletion can also leave these records, so this is a clue, not a loss verdict.
    """
    if not catalog_present or not mapping:
        return []
    try:
        store.table(db, "main", "project_idempotency_keys", ("key", "project_id", "created_at_ms"))
    except store.RecoveryError:
        return []  # Some versions have no recognizable creation-key table.
    existing = set(data[ps.PROJECTS]) | set(server)
    existing.update(ps.string(r[0]) for r in db.execute("SELECT DISTINCT project_id FROM main.project_roots"))
    occupied = {key.casefold() for key in existing}
    refs = Counter(identifier for pairs in data.get(ps.MAPPING, {}).values()
                   for did, sid in pairs.items() for identifier in {did.casefold(), sid.casefold()})
    candidates = []
    for did, sid in sorted(mapping.items()):
        if (not core.ID.fullmatch(did) or not core.ID.fullmatch(sid)
                or refs[did.casefold()] != 1 or refs[sid.casefold()] != 1
                or did.casefold() in occupied or sid.casefold() in occupied):
            continue
        candidates.append((did, sid))
    if not candidates:
        return []
    # Index the creation keys once. Check every reference to either ID, even
    # a differently cased or reversed key, without repeated table scans.
    keys = defaultdict(list)
    wanted = {identifier.casefold() for pair in candidates for identifier in pair}
    for key, project in db.execute("SELECT key,project_id FROM main.project_idempotency_keys"):
        for identifier in {v.casefold() for v in (key, project) if isinstance(v, str)} & wanted:
            keys[identifier].append((key, project))
    return [dict(desktopId=did, serverId=sid) for did, sid in candidates
            if keys[did.casefold()] == keys[sid.casefold()] == [(did, sid)]]


@core.public
def browse(home, titles=False, *, _identities=False):
    """List each project's union of IDs, including archived and one-sided rows."""
    home = audit._profile(home)
    with recovery_check._inspect_databases(home) as db:
        threads, titles = _threads(db, titles is True)
        data, mapping, pending, incomplete, catalog_present = _settings(db, home)
        server = _server_projects(db)
        groups, desktop_index, server_index, free, unknown = _projects(data, mapping, server)
        order_unreadable = False
        if _identities:
            # Only the private health comparison needs the underlying keys.
            # Do not expose them in the member browser's CLI or summary.
            for key, group in desktop_index.items():
                group["desktopId"] = key
                item = data[ps.PROJECTS][key]
                group["activeLocal"] = item.get("hostId", "local") == "local" and not item.get("inactive")
            for key, group in server_index.items():
                group["serverId"] = key
            eligible = list(_active_pairs(data, desktop_index, server))
            for _, group in eligible:
                group["activeUnlinkedPair"] = True
            order_unreadable = _order_hints(db, eligible)
        assigned, marked = data.get(ps.ASSIGNMENTS, {}), set(data.get(ps.PROJECTLESS, []))
        hosts = data.get(ps.HOSTS, {})
        for tid in sorted(set(threads) | set(assigned) | marked | pending):
            row, link = threads.get(tid, {}), assigned.get(tid)
            key = link.get("projectId") if link else None
            sid = row.get("project_id")
            left = desktop_index.get(key, unknown) if key is not None else None
            right = server_index.get(ps.string(sid), unknown) if sid is not None else None
            blocked = (hosts.get(tid, "local") != "local" or (link and not audit._local(link))
                       or row.get("attached_thread_parent_id")
                       or any(ps.child_or_internal(row.get(k)) for k in ("source", "thread_source"))
                       or (key in data.get(ps.PROJECTS, {}) and data[ps.PROJECTS][key].get("hostId") == "other")
                       or (sid in server and server[sid].get("hostId") == "other"))
            status = _classify(row, left, right, tid in marked, blocked, unknown)
            archive = row.get("archived")
            entry = dict(id=tid, status=status, pending=tid in pending,
                         archived=bool(archive) if archive in (0, 1) else None,
                         cwd=ps.string(row.get("cwd") or "", allow_empty=True),
                         title=ps.string(row.get("title") or "", allow_empty=True))
            if left:
                left["rows"].append(entry)
            if right and right is not left:
                right["rows"].append(entry)
            if not left and not right:
                bucket = free if tid in marked and not blocked else unknown
                bucket["rows"].append(entry)
        if not unknown["rows"]:
            groups.remove(unknown)
        result = dict(projects=groups, desktop=len(desktop_index), server=len(server_index),
                    paired=sum(p["kind"] == "paired" for p in groups), pending=len(pending),
                    migrationIncomplete=incomplete, titles=titles)
        if _identities:
            result["sidebarOrderUnreadable"] = order_unreadable
            result["retainedIdentity"] = _retained_pairs(db, data, mapping, server, catalog_present)
        return result


def totals(report):
    """Count conflicting IDs once even when listed under two different projects."""
    unique = {row["id"]: row for group in report["projects"] for row in group["rows"]}
    return dict(desktop=report["desktop"], server=report["server"], paired=report["paired"],
                pending=report["pending"], migrationIncomplete=report["migrationIncomplete"],
                distinctIDs=len(unique), archived=sum(r["archived"] is True for r in unique.values()),
                counts=dict(Counter(r["status"] for r in unique.values())))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("home", type=Path, help="Closed Codex profile with both local databases")
    parser.add_argument("--details", action="store_true", help="Include private IDs, project names and paths")
    parser.add_argument("--titles", action="store_true", help="Include private titles with --details")
    args = parser.parse_args(argv)
    if args.titles and not args.details:
        parser.error("--titles requires --details")
    try:
        report = browse(args.home.absolute(), args.titles)
    except (store.RecoveryError, OSError) as exc:
        parser.exit(1, (str(exc) if isinstance(exc, store.RecoveryError) else "Could not access the profile.") + "\n")
    print(json.dumps(report if args.details else totals(report), indent=2))


if __name__ == "__main__":
    main()
