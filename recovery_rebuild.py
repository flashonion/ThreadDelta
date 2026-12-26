"""Create a fresh, local-only project in the same offline batch as its memberships.

The old registration supplies a display name and ordered directories only.
An imported checklist can never request a new registration.
"""
from pathlib import Path
import sqlite3
import time
import uuid

import project_snapshot as ps
import recovery_home
import recovery_store as store
from recovery_store import require

ORDER = "project-order"
TABLES = {
    "projects": ("id", "name", "metadata", "position", "created_at_ms", "updated_at_ms"),
    "project_roots": ("project_id", "position", "path"),
    "project_idempotency_keys": ("key", "project_id", "created_at_ms"),
}


class Selection(dict):
    """Only an explicit in-app review can carry a proposed registration."""
    def __init__(self, plan, spec):
        super().__init__(plan)
        self.spec = spec


def schema(db):
    for name, fields in TABLES.items():
        require(store.table(db, "main", name, fields) == set(fields),
                "Project creation requires the supported project schema. Use an existing local target.")


def root_identities(paths):
    identities = []
    for raw in store.roots(paths):
        p = Path(raw)
        require(recovery_home._local_drive(p) and
                ".chatgpt-projects" not in [s.casefold() for s in p.parts],
                "Choose a local folder outside ChatGPT project storage.")
        try:
            for parent in [*reversed(p.parents), p]:
                require(recovery_home._ordinary(parent, directory=True),
                        "The original folder must be a local directory without links.")
            st = p.stat()
        except OSError as exc:
            raise store.RecoveryError("An original project directory is missing or inaccessible.") from exc
        identities.append([st.st_dev, st.st_ino])
    require(len(set(map(tuple, identities))) == len(identities), "Duplicate project roots.")
    return identities


def _host(data, home):
    maps = data[ps.MAPPING]
    # Preserve the client's exact spelling of an existing matching host.
    store.local_mapping(maps, home)
    matches = [k for k in maps if k.startswith("local:") and Path(k[6:]).is_absolute()
               and store.norm(k[6:]) == store.norm(str(home))]
    require(matches or not maps, "This Desktop host mapping does not match the selected profile.")
    return matches[0] if matches else "local:" + str(home)


def _order(db):
    rows = db.execute("SELECT value FROM desk.settings WHERE scope='global' AND key=?", (ORDER,)).fetchall()
    require(len(rows) <= 1)
    return ps.strings(ps.decode(rows[0][0])) if rows else None


def _next(db):
    n = db.execute("SELECT COALESCE(MAX(position)+1,0) FROM main.projects").fetchone()[0]
    require(type(n) is int and 0 <= n < 2**63)
    return n


def propose(db, home, data, original, known_server):
    now = time.time_ns() // 1_000_000
    # UUIDv7 timestamp and version, retaining the RFC variant and random bits.
    server = uuid.UUID(int=(now << 80) | (7 << 76) | (uuid.uuid4().int & ((1 << 76) - 1)))
    return dict(target=str(uuid.uuid4()), server=str(server), created=now, host=_host(data, home),
                position=_next(db), rootIds=root_identities(original["rootPaths"]), oldServer=known_server)


def _registered(data, home, key, sid, record, order):
    catalog = data[ps.PROJECTS]
    references = [(host, old, val) for host, pairs in data[ps.MAPPING].items()
                  for old, val in ps.record(pairs).items() if key in (old, val) or sid in (old, val)]
    require(sid not in catalog and sid not in order)
    if key in catalog:
        require(catalog[key] == record and references == [(_host(data, home), key, sid)]
                and order.count(key) == 1, "The pending Desktop project changed. Review it in Codex.")
        return True
    require(not references and key not in order and
            not any(isinstance(v, dict) and v.get("projectId") in (key, sid)
                    for v in data.get(ps.ASSIGNMENTS, {}).values()),
            "A new project ID is already referenced by Desktop.")
    return False


def _server(db, key, sid, spec, dest):
    rows = [tuple(r) for r in db.execute(
        "SELECT id,name,metadata,position,created_at_ms,updated_at_ms FROM main.projects WHERE id IN (?,?)",
        (key, sid))]
    roots = [tuple(r) for r in db.execute(
        "SELECT project_id,position,path FROM main.project_roots WHERE project_id IN (?,?) ORDER BY position",
        (key, sid))]
    keys = [tuple(r) for r in db.execute(
        "SELECT key,project_id,created_at_ms FROM main.project_idempotency_keys "
        "WHERE key IN (?,?) OR project_id IN (?,?)", (key, sid, key, sid))]
    if not rows:
        require(not keys and not roots and _next(db) == spec["position"] and
                not db.execute("SELECT 1 FROM main.threads WHERE project_id IN (?,?) LIMIT 1",
                               (key, sid)).fetchone(), "The project catalog changed. Refresh before rebuilding.")
        return False
    stamp = spec["created"]
    require(rows == [(sid, dest["name"], "{}", spec["position"], stamp, stamp)] and
            roots == [(sid, i, p) for i, p in enumerate(dest["roots"])] and keys == [(key, sid, stamp)],
            "The pending server project changed. Review it in Codex.")
    return True


def inspect(db, home, data, original, spec, initial=False, ids=()):
    """Each side must be absent or an exact match for its pending registration."""
    schema(db)
    key, sid, stamp = spec["target"], spec["server"], spec["created"]
    require(uuid.UUID(key).version == 4 and uuid.UUID(sid).version == 7 and
            uuid.UUID(sid).int >> 80 == stamp and original["id"] not in (key, sid))
    name = ps.string(original["name"]).strip()
    require(len(name) <= 255 and name.isprintable(), "Check the original project name.")
    paths = original["rootPaths"]
    require(root_identities(paths) == spec["rootIds"] and _host(data, home) == spec["host"],
            "The profile or project folder changed after review.")
    catalogs = data[ps.PROJECTS]
    require(original["id"] not in catalogs, "The earlier project is still registered in Desktop.")
    # A surviving server project may have moved to another folder. Check the
    # original creation key even when its Desktop mapping is already missing.
    old_id = original["id"]
    key_row = db.execute("SELECT project_id FROM main.project_idempotency_keys WHERE key=?", (old_id,)).fetchone()
    previous = (old_id, spec["oldServer"], store.local_mapping(data[ps.MAPPING], home).get(old_id),
                key_row[0] if key_row else None)
    require(not db.execute("SELECT 1 FROM main.projects WHERE id IN (?,?,?,?)", previous).fetchone(),
            "The original project still exists in the server. Check the existing registration.")
    for prior in previous:
        if prior is not None:
            store.pending(data, home, set(), old_id, prior)
    store.pending(data, home, set(ids), key, sid)
    occupied = [store.norm(p) for other, v in catalogs.items() if other != key for p in ps.strings(v["rootPaths"])]
    occupied += [store.norm(r[0]) for r in db.execute(
        "SELECT path FROM main.project_roots WHERE project_id!=?", (sid,))]
    require(set(store.roots(paths)).isdisjoint(occupied),
            "The original directory is already registered. Use Find from backup for the existing project.")
    dest = dict(target=key, server=sid, name=name, roots=paths)
    record = dict(id=key, name=name, rootPaths=paths, createdAt=stamp, updatedAt=stamp)
    order = _order(db)
    desk = _registered(data, home, key, sid, record, order or [])
    server = _server(db, key, sid, spec, dest)
    if initial:
        require(not desk and not server, "The new project already exists. Review its memberships.")
    return dest, (desk, server), record, order


def require_anchor(plan, rows):
    roots = store.roots(plan["original"]["rootPaths"])
    require(any(e["evidence"] == "prior" and
                any(Path(store.norm(rows[e["id"]]["cwd"])).is_relative_to(root) for root in roots)
                for e in plan["entries"] if rows[e["id"]]["cwd"]),
            "Select at least one historical member whose working directory matches the original project.")


def _allow_registration(action, table, column, schema, trigger):
    if action in (sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE):
        allowed = not trigger and (
            (schema == "main" and table in TABLES and action == sqlite3.SQLITE_INSERT) or
            (schema == "desk" and table == "settings" and
             (action == sqlite3.SQLITE_INSERT or (action == sqlite3.SQLITE_UPDATE and column == "value"))))
        if not allowed:
            return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def register(db, home, data, receipt):
    """Only called after a durable receipt, backups and validation of membership states."""
    spec = receipt["newProject"]
    dest, (desktop_done, server_done), record, order = inspect(
        db, home, data, receipt["plan"]["original"], spec, ids=receipt["changed"])
    key, sid, stamp = spec["target"], spec["server"], spec["created"]
    db.set_authorizer(_allow_registration)
    try:
        if not server_done:
            db.execute("INSERT OR ABORT INTO main.projects (id,name,metadata,position,created_at_ms,updated_at_ms) "
                       "VALUES (?,?,'{}',?,?,?)", (sid, dest["name"], spec["position"], stamp, stamp))
            db.executemany("INSERT OR ABORT INTO main.project_roots(project_id,position,path) VALUES(?,?,?)",
                           [(sid, i, p) for i, p in enumerate(dest["roots"])])
            db.execute("INSERT OR ABORT INTO main.project_idempotency_keys(key,project_id,created_at_ms) VALUES(?,?,?)",
                       (key, sid, stamp))
        if not desktop_done:
            mappings = dict(data[ps.MAPPING])
            mappings[spec["host"]] = {**mappings.get(spec["host"], {}), key: sid}
            store.update_desktop(db, ps.PROJECTS, {**data[ps.PROJECTS], key: record}, True)
            store.update_desktop(db, ps.MAPPING, mappings, True)
            store.update_desktop(db, ORDER, (order or []) + [key], order is not None)
            hosts = dict(data.get(ps.HOSTS, {}))
            for tid in receipt["changed"]:
                hosts.setdefault(tid, "local")
            if hosts != data.get(ps.HOSTS):
                store.update_desktop(db, ps.HOSTS, hosts, ps.HOSTS in data)
    finally:
        db.set_authorizer(None)


def undo_hosts(db, data, receipt):
    """Undo only local host markers introduced by this batch."""
    added = set(receipt["newHostIds"])
    require(added <= set(receipt["changed"]))
    hosts = dict(data.get(ps.HOSTS, {}))
    for tid in added:
        if tid in hosts:
            require(hosts[tid] == "local")
            del hosts[tid]
    if not hosts and not receipt["hadHosts"]:
        hosts = None
    if hosts != data.get(ps.HOSTS):
        store.update_desktop(db, ps.HOSTS, hosts, ps.HOSTS in data)
