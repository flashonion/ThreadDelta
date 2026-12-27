"""Read offline Codex state copies and create a private ThreadDelta project snapshot.

Python 3.8+, standard library only. This never starts Codex or edits a database.
The output contains project names, roots, thread IDs and working directories.
"""

import argparse
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import sqlite3


PROJECTS = "local-projects"
ASSIGNMENTS = "thread-project-assignments"
PROJECTLESS = "projectless-thread-ids"
MAPPING = "app-server-project-id-by-legacy-project-id-by-host"
HOSTS = "thread-project-membership-host-ids"
KEYS = (PROJECTS, ASSIGNMENTS, PROJECTLESS, MAPPING, HOSTS)
BACKINGS = ("chatGptBacking", "chatGptBackingCreation", "retiredChatGptBacking")


class SnapshotError(ValueError):
    """Only report structural errors. Input values may contain private data."""


def require(condition, message="Invalid or unsupported project metadata."):
    if not condition:
        raise SnapshotError(message)


def record(value):
    require(isinstance(value, dict))
    return value


def string(value, *, allow_empty=False):
    require(isinstance(value, str) and "\0" not in value and (allow_empty or value.strip()))
    return value


def strings(value):
    require(isinstance(value, list))
    return [string(item) for item in value]


def unique_pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, "Duplicate keys in input.")
        result[key] = value
    return result


def decode(raw):
    require(isinstance(raw, (str, bytes)))
    return json.loads(raw, object_pairs_hook=unique_pairs)


def project(key, name, roots, metadata):
    paths = strings(roots)
    linked = metadata.get("linked") is True or any(
        metadata.get(prefix + key) is not None
        for key in BACKINGS for prefix in ("", "codex.")
    ) or any(
        ".chatgpt-projects" in p.replace("\\", "/").lower().split("/") for p in paths
    )
    result = dict(id=string(key), name=string(name, allow_empty=True),
                  rootPaths=paths, linked=linked)
    # Preserve disqualifying evidence without exporting host names or cloud IDs.
    if metadata.get("hostId", "local") != "local":
        result["hostId"] = "other"
    if any(metadata.get(k) for k in ("inactive", "deleted", "deletedAt", "retired")):
        result["inactive"] = True
    return result


def desktop_data(state):
    """Preserve missing fields. An omitted list provides no negative evidence."""
    record(state)
    require(any(k in state for k in (PROJECTS, ASSIGNMENTS, PROJECTLESS)),
            "No recognized desktop membership fields. Check the snapshot and version.")
    out = {}
    if PROJECTS in state:
        projects = out[PROJECTS] = {}
        for key, item in record(state[PROJECTS]).items():
            require(record(item).get("id") == key, "Conflicting desktop project IDs.")
            projects[key] = project(key, item.get("name"), item.get("rootPaths"), item)
    if ASSIGNMENTS in state:
        assignments = out[ASSIGNMENTS] = {}
        for key, item in record(state[ASSIGNMENTS]).items():
            string(key)
            if item is None:
                assignments[key] = None
                continue
            if string(record(item).get("projectKind")) == "local":
                assignments[key] = dict(projectKind="local", projectId=string(item.get("projectId")))
            else:
                assignments[key] = dict(projectKind="other", projectId=None)
            if item.get("hostId", "local") != "local":
                assignments[key]["hostId"] = "other"
    if PROJECTLESS in state:
        out[PROJECTLESS] = strings(state[PROJECTLESS])
    if HOSTS in state:
        out[HOSTS] = {
            string(tid): "local" if string(host) == "local" else "other"
            for tid, host in record(state[HOSTS]).items()
        }
    if MAPPING in state:
        hosts = out[MAPPING] = {}
        for host, pairs in record(state[MAPPING]).items():
            if host == "local" or host.startswith("local:"):
                hosts[f"local:{len(hosts) + 1}"] = {
                    string(k): string(v) for k, v in record(pairs).items()
                }
    return out


def check_sidecars(path):
    for suffix in ("-wal", "-journal"):
        extra = path.with_name(path.name + suffix)
        if extra.exists() and extra.stat().st_size:
            raise SnapshotError(
                "Found a non-empty WAL or rollback journal. Export a consistent standalone "
                "snapshot after closing Codex. Keep the original database and sidecars together."
            )


@contextmanager
def offline_db(path):
    # immutable=1 avoids even WAL shared-memory or lock-file writes. It must only
    # be used on stable standalone backups, as SQLite may ignore sidecars.
    path = path.resolve(strict=True)
    check_sidecars(path)
    before = path.stat()
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only = ON")
        db.execute("PRAGMA trusted_schema = OFF")
        yield db
    check_sidecars(path)
    after = path.stat()
    require((before.st_size, before.st_mtime_ns, before.st_ino)
            == (after.st_size, after.st_mtime_ns, after.st_ino),
            "The input changed during the read. Use static copies.")


def columns(db, table, required):
    # Only fixed table/column names from this program are used in SQL.
    row = db.execute("SELECT type, sql FROM sqlite_master WHERE name = ?", (table,)).fetchone()
    require(row and row[0] == "table" and row[1].lstrip().upper().startswith("CREATE TABLE"),
            f"Expected an ordinary {table} table.")
    names = {r["name"] for r in db.execute(f"PRAGMA table_info({table})")}
    require(set(required) <= names, f"Unsupported schema in {table}.")
    return names


def read_desktop(path):
    with path.open("rb") as stream:
        is_sqlite = stream.read(16) == b"SQLite format 3\0"
    if not is_sqlite:
        require(path.suffix != ".sqlite", "Invalid desktop SQLite snapshot.")
        return desktop_data(decode(path.read_bytes()))
    with offline_db(path) as db:
        columns(db, "settings", ["scope", "key", "value"])
        placeholders = ",".join("?" for _ in KEYS)
        rows = db.execute(
            f"SELECT key, value FROM settings WHERE scope = 'global' AND key IN ({placeholders})",
            KEYS,
        )
        return desktop_data(unique_pairs((k, decode(v)) for k, v in rows))


def child_or_internal(source):
    """Exclude side chats, auxiliary agents and internal processes from moves."""
    if source is None:
        return False
    token = string(source, allow_empty=True).strip()
    if token.startswith("{"):
        origin = record(decode(token))
        return any(key.lower() in {"subagent", "sub_agent", "internal"} for key in origin)
    token = token.strip('"').lower()
    return token.startswith(("subagent", "sub_agent", "internal:")) or token in {
        "guardian", "guardian_review", "memory_consolidation", "tui_side_chat",
    }


def read_server(path, titles=False):
    with offline_db(path) as db:
        available = columns(db, "threads", ["id", "cwd", "project_id"])
        fields = ["id", "cwd", "project_id"]
        optional = ["creator_account_id", "creator_user_id", "archived", "source", "thread_source",
                    "attached_thread_parent_id"]
        if titles:
            optional.append("title")
        fields.extend(name for name in optional if name in available)
        project_fields = columns(db, "projects", ["id", "name"])
        columns(db, "project_roots", ["project_id", "path", "position"])
        roots = {}
        for pid, path_value in db.execute(
            "SELECT project_id, path FROM project_roots ORDER BY project_id, position"
        ):
            roots.setdefault(string(pid), []).append(string(path_value))
        projects = {}
        meta = "metadata" if "metadata" in project_fields else "'{}'"
        for pid, name, raw in db.execute(f"SELECT id, name, {meta} FROM projects ORDER BY id"):
            require(pid not in projects, "Duplicate project ID.")
            projects[pid] = project(pid, name, roots.pop(pid, []), record(decode(raw)))
        require(not roots, "Found root records without a project.")
        owners, threads = {}, {}
        for row in db.execute(f"SELECT {', '.join(fields)} FROM threads ORDER BY id"):
            item = dict(row)
            key = string(item["id"])
            require(key not in threads, "Duplicate thread ID.")
            pid = item["project_id"]
            if pid is not None:
                string(pid)
            owner = (item.get("creator_account_id"), item.get("creator_user_id"))
            group = owners.setdefault(owner, str(len(owners) + 1)) if any(owner) else None
            require(item.get("archived", 0) in (0, 1))
            threads[key] = dict(
                id=key, cwd=string(item["cwd"], allow_empty=True), projectId=pid,
                archived=bool(item.get("archived")), owner=group,
                child=bool(item.get("attached_thread_parent_id")) or any(
                    child_or_internal(item.get(field)) for field in ("source", "thread_source")
                ),
            )
            if titles and item.get("title") is not None:
                threads[key]["title"] = string(item["title"], allow_empty=True)
        result = {"projects": list(projects.values()), "threads": list(threads.values())}
        if "archived" not in available:
            result["archiveAvailable"] = False
        return result


def snapshot(folder, *, global_state=None, state=None, titles=False):
    require(folder.is_dir(), "Specify a directory containing offline copies.")
    if global_state is None:
        candidates = (folder / ".codex-global-state.sqlite", folder / ".codex-global-state.json")
        global_state = next((p for p in candidates if p.exists()), None)
    if state is None and (folder / "state_5.sqlite").exists():
        state = folder / "state_5.sqlite"
    require(global_state is not None or state is not None,
            "No Codex project files found. Use --global-state or --state for renamed copies.")
    return {
        "format": "ThreadDelta/projects-1",
        "desktop": read_desktop(global_state) if global_state is not None else None,
        "server": read_server(state, titles) if state is not None else None,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, metavar="COPY_DIR")
    parser.add_argument("--state", type=Path, help="Path to a separate state_5.sqlite copy")
    parser.add_argument("--global-state", type=Path, help="Explicit desktop SQLite, JSON or .bak copy")
    parser.add_argument("--titles", action="store_true", help="Include private thread titles if available")
    parser.add_argument("-o", "--output", type=Path, required=True, help="New private JSON file")
    args = parser.parse_args(argv)
    try:
        result = snapshot(args.folder, state=args.state, global_state=args.global_state,
                          titles=args.titles)
        data = json.dumps(result, separators=(",", ":"), allow_nan=False)
        with open(args.output, "x", encoding="utf-8", opener=private_open) as stream:
            stream.write(data + "\n")
    except SnapshotError as exc:
        parser.error(str(exc))
    except FileExistsError:
        parser.error("Output exists. Choose a new file.")
    except (sqlite3.Error, OSError, ValueError, RecursionError):
        parser.error("Could not read the offline copies or create the output. Check files and permissions.")
    print("Private snapshot saved. Keep project names, IDs, paths and optional titles local.")


def private_open(path, flags):
    return os.open(path, flags, 0o600)


if __name__ == "__main__":
    main()
