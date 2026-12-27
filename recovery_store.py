"""Offline, narrow SQLite operations for the optional project recovery assistant."""
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time
import uuid

import project_snapshot as ps

SERVER = "state_5.sqlite"
DESKTOP = ".codex-global-state.sqlite"
VAULT = ".threaddelta-recovery"
ASSIGN = ps.ASSIGNMENTS
FREE = ps.PROJECTLESS
DELETIONS = "app-server-pending-project-deletions-by-host"
MIGRATION = "app-server-projects-migration-by-host"
OWNER_MIGRATION = "electron-owner-value:" + MIGRATION + ":"
WORKSPACE = "thread-workspace-state-v1:"


class RecoveryError(Exception):
    def __init__(self, message, folder=None):
        super().__init__(message)
        self.folder = str(folder) if folder else None


def require(ok, message="Unsupported or inconsistent Codex records. No automatic repair is available."):
    if not ok:
        raise RecoveryError(message)


def encode(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(json.dumps(value, allow_nan=False, sort_keys=True).encode()).hexdigest()


def checksum(path):
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1048576), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def regular(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1,
            "Expected ordinary, separate SQLite or checklist files. Check the selected directory.")
    return path


def check_windows_handles(home):
    """Check for open database handles before taking the two write reservations."""
    if os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes
    lib = ctypes.WinDLL("kernel32", use_last_error=True)
    create = lib.CreateFileW
    create.restype = wintypes.HANDLE
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    lib.CloseHandle.argtypes = [wintypes.HANDLE]
    for name in (SERVER, DESKTOP):
        handle = create(str(home / name), 0x80000000, 0, None, 3, 0, None)
        require(handle != wintypes.HANDLE(-1).value,
                "Database is in use or unavailable. Quit all Codex clients and try again.")
        lib.CloseHandle(handle)


def profile(path):
    root = Path(path).expanduser().resolve(strict=True)
    require(root.is_dir())
    for name in (SERVER, DESKTOP):
        regular(root / name)
        for suffix in ("-wal", "-shm", "-journal"):
            sidecar = root / (name + suffix)
            require(not sidecar.is_symlink(), "Unexpected SQLite sidecar link.")
            if sidecar.exists():
                regular(sidecar)
    return root


def table(db, schema, name, required):
    sql = db.execute(f"SELECT sql FROM {schema}.sqlite_master WHERE type='table' AND name=?",
                     (name,)).fetchone()
    require(sql and sql[0].lstrip().upper().startswith("CREATE TABLE"))
    cols = {row[1] for row in db.execute(f"PRAGMA {schema}.table_info({name})")}
    require(set(required) <= cols, "The selected database schema is unsupported.")
    return cols


@contextmanager
def connect(home, write=False):
    """Reserve both writers for mutations. ATTACH alone is not crash-atomic under WAL."""
    if write:
        check_windows_handles(home)
    mode = "?mode=rw" if write else "?mode=ro"
    with closing(sqlite3.connect((home / SERVER).as_uri() + mode, uri=True,
                                 isolation_level=None, timeout=1)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("ATTACH DATABASE ? AS desk", ((home / DESKTOP).as_uri() + mode,))
        if write:
            for schema in ("main", "desk"):
                require(db.execute(f"PRAGMA {schema}.journal_mode").fetchone()[0]
                        in ("delete", "truncate", "persist", "wal"), "Unsafe journal mode.")
                db.execute(f"PRAGMA {schema}.synchronous=FULL")
        else:
            db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        try:
            require(db.execute("PRAGMA desk.user_version").fetchone()[0] == 1,
                    "Expected Desktop settings database version 1. Use read-only checks on other versions.")
            table(db, "desk", "settings", ("scope", "key", "value"))
            table(db, "main", "projects", ("id", "name", "metadata"))
            table(db, "main", "project_roots", ("project_id", "path", "position"))
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise


def settings(db, ids):
    wanted = list(ps.KEYS) + [DELETIONS, MIGRATION] + [WORKSPACE + key for key in ids]
    out = {}
    for start in range(0, len(wanted), 400):
        params = wanted[start:start + 400]
        marks = ",".join("?" for _ in params)
        where = f"key IN ({marks})"
        if start == 0:
            where += " OR substr(key,1,?)=?"
            params += [len(OWNER_MIGRATION), OWNER_MIGRATION]
        query = f"SELECT key,value FROM desk.settings WHERE scope='global' AND ({where})"
        for k, v in db.execute(query, params):
            require(k not in out and isinstance(v, str))
            out[k] = ps.decode(v)
    for k in (ps.PROJECTS, ps.MAPPING, ASSIGN, ps.HOSTS):
        ps.record(out.get(k, {}))
    require(ps.PROJECTS in out and ps.MAPPING in out and FREE in out,
            "Desktop catalog, ID mapping or unassigned markers unavailable. Create a local target first.")
    free = ps.strings(out[FREE])
    require(len(set(free)) == len(free), "Duplicate unassigned markers. Inspect the snapshots first.")
    return out


def norm(text):
    path = ps.string(text)
    if os.name == "nt" and path.startswith("\\\\?\\"):
        path = path[4:]
        if path.upper().startswith("UNC\\"):
            path = "\\\\" + path[4:]
    require(Path(path).is_absolute() and ".." not in Path(path).parts, "Expected an absolute project folder.")
    return os.path.normcase(os.path.normpath(path))


def roots(paths):
    result = [norm(p) for p in ps.strings(paths)]
    require(result and len(set(result)) == len(result) and all(Path(p).parent != Path(p) for p in result),
            "A distinct, non-root local project folder is required.")
    return result


def rollout_identity(home, tid, raw):
    """Check local file metadata only. Never open or resolve a transcript path."""
    import recovery_home
    message = ("A transcript is missing, empty, linked or outside the selected profile, "
               "or its name does not match the thread ID. Check the original files.")
    try:
        path = Path(norm(raw))
        require(any(path.is_relative_to(home / name) for name in ("sessions", "archived_sessions"))
                and recovery_home._local_drive(path), message)
        filename = os.path.normcase(tid + ".jsonl")
        require(path.name == filename or path.name.endswith("-" + filename), message)
        # Check each component in order, before accessing any children of a link.
        for parent in reversed(path.parents):
            if parent.is_relative_to(home):
                require(recovery_home._ordinary(parent, directory=True), message)
        require(recovery_home._ordinary(path), message)
        info = path.lstat()
        require(info.st_size > 0, message)
        return str(path), info.st_dev, info.st_ino
    except (OSError, ValueError, RecoveryError) as exc:
        raise RecoveryError(message) from exc


def shared_files(db, claims):
    """Find selected transcript paths also claimed by any other thread.

    Values are normalized paths from rollout_identity. Only read the path
    column for unrelated IDs. Never probe files outside the selection.
    """
    selected = set(claims.values())
    if not selected:
        return set()
    seen, shared = set(), set()
    for raw, in db.execute("SELECT rollout_path FROM main.threads WHERE rollout_path IS NOT NULL"):
        try:
            # Compare aliases in unselected rows lexically. Keep the strict
            # no-parent traversal rule for every actual filesystem probe.
            raw_path = os.path.normpath(ps.string(raw))
            if os.name != "nt" and raw_path.startswith("//"):
                raw_path = raw_path[1:]
            path = norm(raw_path)
        except (RecoveryError, ps.SnapshotError):
            continue
        if path in selected:
            if path in seen:
                shared.add(path)
            seen.add(path)
    return {tid for tid, path in claims.items() if path in shared}


def local_mapping(raw, home):
    found = []
    for k, pairs in ps.record(raw).items():
        if k.startswith("local:") and Path(k[6:]).is_absolute() and norm(k[6:]) == norm(str(home)):
            found.append(ps.record(pairs))
    require(len(found) <= 1, "More than one local profile matches this directory.")
    return found[0] if found else {}


def pending(settings, home, ids, target, server):
    for k, value in settings.items():
        if k == MIGRATION or k.startswith(OWNER_MIGRATION):
            marker = local_mapping(value, home)
            queued = ps.strings(marker.get("pendingThreadAssignmentIds", []))
            require(not ids.intersection(queued), "A selected chat is awaiting Desktop migration.")
        if k.startswith(WORKSPACE):
            require(not ps.record(value).get("pendingCoreUpdate"),
                    "A selected workspace change is pending.")
    deleting = local_mapping(settings.get(DELETIONS, {}), home)
    blocked = set(deleting)
    for row in deleting.values():
        blocked.add(ps.record(row).get("projectId"))
    require(not {server, target}.intersection(blocked), "The target project is pending deletion.")


def target_info(db, data, home, plan, key):
    item = ps.record(data[ps.PROJECTS][key])
    require(item.get("id") == key and item.get("hostId", "local") == "local")
    local = ps.project(key, item.get("name"), item.get("rootPaths"), item)
    maps = data[ps.MAPPING]
    mapping = local_mapping(maps, home)
    sid = ps.string(mapping.get(key))
    require(sum(1 for name, pairs in maps.items() if name.startswith("local")
                for k, v in ps.record(pairs).items() if k == key or v == sid) == 1,
            "Ambiguous project ID mapping between Desktop and the server.")
    rows = db.execute("SELECT name,metadata FROM projects WHERE id=?", (sid,)).fetchall()
    require(len(rows) == 1, "Cannot find the target in the local server.")
    paths = [row[0] for row in db.execute(
        "SELECT path FROM project_roots WHERE project_id=? ORDER BY position", (sid,))]
    metadata = ps.record(ps.decode(rows[0]["metadata"]))
    server = ps.project(sid, rows[0]["name"], paths, metadata)
    require(all(not item["linked"] and not item.get("inactive") and item.get("hostId", "local") == "local"
                for item in (local, server)),
            "Only active local projects without a cloud link are eligible.")
    require(roots(local["rootPaths"]) == roots(paths) == roots(plan["original"]["rootPaths"]),
            "The target must have the same folders in the same order as the reviewed project.")
    pending(data, home, {e["id"] for e in plan["entries"]}, key, sid)
    return dict(target=key, server=sid, name=local["name"], roots=local["rootPaths"])


def thread_rows(db, ids):
    fields = ["id", "project_id", "cwd", "source", "archived"]
    cols = table(db, "main", "threads", fields)
    optional = ("attached_thread_parent_id", "creator_account_id", "creator_user_id", "thread_source",
                "rollout_path")
    fields += [k for k in optional if k in cols]
    owners = [k for k in ("creator_account_id", "creator_user_id") if k in cols]
    if owners:
        found = db.execute("SELECT DISTINCT " + ",".join(owners) + " FROM threads WHERE "
                           + " OR ".join(k + " IS NOT NULL" for k in owners) + " LIMIT 2").fetchall()
        require(len(found) <= 1, "Mixed account identities detected. Use a single-account profile.")
    rows = {}
    for i in range(0, len(ids), 400):
        batch = ids[i:i + 400]
        marks = ",".join("?" for _ in batch)
        for row in db.execute("SELECT " + ",".join(fields) +
                              f" FROM main.threads WHERE id IN ({marks})", batch):
            r = dict(row)
            require(r["id"] not in rows)
            require(r["archived"] in (0, 1), "A selected chat has an unsupported archive state.")
            require(not r.get("attached_thread_parent_id") and
                    not any(ps.child_or_internal(r.get(k)) for k in ("source", "thread_source")),
                    "A selected ID belongs to a child or internal thread.")
            rows[r["id"]] = r
    require(set(rows) == set(ids), "One or more reviewed threads are missing from the current database.")
    return rows


def _authorize(action, table, column, schema, trigger):
    # Do not allow a trigger or foreign-key action to rewrite other tables.
    if action in (sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE, sqlite3.SQLITE_INSERT):
        ok = not trigger and (
            (schema == "main" and table == "threads" and
             action == sqlite3.SQLITE_UPDATE and column == "project_id") or
            (schema == "desk" and table == "settings" and
             (action != sqlite3.SQLITE_UPDATE or column == "value")))
        if not ok:
            return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def update_server(db, tid, expected, target):
    # Explicit ABORT overrides schema-level ON CONFLICT REPLACE, whose implicit
    # deletions SQLite does not include in rowcount or the authorizer callback.
    before = db.total_changes
    cur = db.execute("UPDATE OR ABORT main.threads SET project_id=? WHERE id=? AND project_id IS ?",
                     (target, tid, expected))
    require(cur.rowcount == db.total_changes - before == 1, "The selected chat changed during recovery.")


def update_desktop(db, key, value, exists):
    require(key in (ASSIGN, FREE, ps.HOSTS) or
            (key in (ps.PROJECTS, ps.MAPPING, "project-order") and value is not None))
    before = db.total_changes
    if value is None:
        cur = db.execute("DELETE FROM desk.settings WHERE scope='global' AND key=?", (key,))
    elif exists:
        cur = db.execute("UPDATE OR ABORT desk.settings SET value=? WHERE scope='global' AND key=?",
                         (encode(value), key))
    else:
        cur = db.execute("INSERT OR ABORT INTO desk.settings(scope,key,value) VALUES('global',?,?)",
                         (key, encode(value)))
    require(cur.rowcount == db.total_changes - before == 1, "Unexpected settings row count.")


def fsync_dir(path):
    if os.name != "nt":
        fd = os.open(path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def save_json(path, data):
    text = encode(data)
    require(len(text) < 64 * 1024 * 1024 - 1024, "Too much metadata for a recovery receipt.")
    tmp = path.with_name(uuid.uuid4().hex + ".tmp")
    with open(tmp, "x", encoding="utf-8", opener=ps.private_open) as stream:
        stream.write(text)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)
    fsync_dir(path.parent)


def new_folder(home):
    vault = home / VAULT
    vault.mkdir(exist_ok=True, mode=0o700)
    require(vault.resolve() == vault and not vault.is_symlink(), "Unexpected backup directory link.")
    if os.name != "nt":
        require(vault.stat().st_mode & 0o077 == 0 and vault.stat().st_uid == os.getuid(),
                "The recovery directory must be private to the current user.")
    folder = vault / uuid.uuid4().hex
    folder.mkdir(mode=0o700)
    fsync_dir(home)
    fsync_dir(vault)
    return folder


def copy_databases(home, folder):
    """The caller holds write reservations. SQLite backup reads committed WAL frames."""
    hashes = {}
    for name in (SERVER, DESKTOP):
        dest = folder / name
        with open(dest, "xb", opener=ps.private_open):
            pass
        limit = time.monotonic() + 300

        def progress(status, remaining, total):
            if time.monotonic() > limit:
                raise RecoveryError("The backup timed out. Ensure Codex is closed.")

        with closing(sqlite3.connect((home / name).as_uri() + "?mode=ro", uri=True,
                                     timeout=1)) as src, closing(sqlite3.connect(dest)) as out:
            src.backup(out, pages=256, progress=progress)
            require(out.execute("PRAGMA quick_check").fetchall() == [("ok",)],
                    "Backup integrity check failed.")
        ps.check_sidecars(dest)
        with dest.open("r+b") as stream:
            os.fsync(stream.fileno())
        hashes[name] = checksum(dest)
    fsync_dir(folder)
    return hashes
