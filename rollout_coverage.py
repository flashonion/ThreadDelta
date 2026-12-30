"""Count indexed Codex rollout paths in a closed, disposable profile copy.

Metadata only: does not inspect transcript contents or prove a chat can resume.
No IDs or paths are included in the report. Python 3.10+; standard library.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import sqlite3
import sys

import project_snapshot as ps
import recovery_home as locator
import recovery_store as store

STATUSES = ("presentAtIndexedPath", "absentAtIndexedPath", "unverifiedPath",
            "unusableAtIndexedPath", "sharedIndexedPath")


def _source_path(raw):
    # Extended-length drive paths are stored by some Windows builds. Map only
    # ordinary drive paths; never interpret a foreign OS path or a UNC share.
    if not isinstance(raw, str) or not raw.strip() or "\0" in raw:
        return None
    if os.name == "nt" and raw.startswith("\\\\?\\"):
        raw = raw[4:]
    path = Path(raw)
    if not path.is_absolute() or ".." in path.parts or path == path.parent:
        return None
    if os.name == "nt" and (len(path.drive) != 2 or path.drive[1] != ":"
                            or any(":" in part or part.endswith((" ", "."))
                                   for part in path.parts[1:])):
        return None
    if os.name != "nt" and (raw.startswith("//") or "\\" in raw):
        return None
    return path


def _relative(raw, original_home):
    path = _source_path(raw)
    if path is None:
        return None
    try:
        relative = path.relative_to(original_home)
    except ValueError:
        return None
    if (len(relative.parts) < 2 or os.path.normcase(relative.parts[0]) not in ("sessions", "archived_sessions")
            or not relative.name.lower().endswith((".jsonl", ".jsonl.zst"))):
        return None
    return relative


def _availability(copy, relative):
    # Do not resolve or open transcript paths. Check each component before
    # examining its children; a link, device, or hard link is not evidence.
    path = copy
    try:
        for part in relative.parts[:-1]:
            path /= part
            if not locator._ordinary(path, directory=True):
                return "unusableAtIndexedPath"
        path /= relative.name
        if not locator._ordinary(path) or path.lstat().st_size <= 0:
            return "unusableAtIndexedPath"
        return "presentAtIndexedPath"
    except FileNotFoundError:
        return "absentAtIndexedPath"
    except OSError:
        return "unusableAtIndexedPath"


def scan(copy, original_home, project_id=None):
    copy = Path(copy).absolute()
    original = _source_path(os.fspath(original_home))
    ps.require(original is not None, "Enter the original absolute profile path on the same OS.")
    ps.require(locator.eligible_folder(copy), "Choose an ordinary local working copy.")
    ps.require(not copy.is_relative_to(original) and not original.is_relative_to(copy),
               "Choose a separate disposable copy, not the original profile.")
    # Do not let the SQLite helper resolve a database or sidecar link.
    path = copy / store.SERVER
    ps.require(locator._ordinary(path), "Expected a separate state_5.sqlite copy.")
    for suffix in ("-wal", "-journal", "-shm"):
        try:
            ps.require(locator._ordinary(copy / (store.SERVER + suffix)),
                       "Use ordinary, matching database sidecars.")
        except FileNotFoundError:
            pass
    with ps.offline_db(path) as db:
        cols = ps.columns(db, "threads", ["id", "rollout_path"])
        ps.require(db.execute("PRAGMA quick_check(1)").fetchone()[0] == "ok",
                   "Database structural check failed.")
        fields = "rollout_path, " + ("archived" if "archived" in cols else "NULL")
        # A shared path is ambiguous even if only one claimant is in the project.
        claims = Counter()
        for raw, in db.execute("SELECT rollout_path FROM threads"):
            relative = _relative(raw, original)
            if relative is not None:
                claims[os.path.normcase(str(relative))] += 1
        query, args = f"SELECT {fields} FROM threads", ()
        if project_id is not None:
            ps.require(isinstance(project_id, str) and project_id.strip() and "\0" not in project_id,
                       "Provide a valid exact project ID.")
            ps.require("project_id" in cols, "The server schema has no project ID column.")
            query += " WHERE project_id COLLATE BINARY=?"
            args = (project_id,)
        buckets = {key: dict.fromkeys(STATUSES, 0) for key in ("active", "archived", "archiveUnknown")}
        for raw, archived in db.execute(query, args):
            group = "archived" if archived == 1 else "active" if archived == 0 else "archiveUnknown"
            relative = _relative(raw, original)
            if relative is None:
                status = "unverifiedPath"
            elif claims[os.path.normcase(str(relative))] != 1:
                status = "sharedIndexedPath"
            else:
                status = _availability(copy, relative)
            buckets[group][status] += 1
    total = {key: sum(group[key] for group in buckets.values()) for key in STATUSES}
    return dict(format="ThreadDelta/rollout-coverage-1", scope="all" if project_id is None else "project",
                indexedRows=sum(total.values()), counts=total, byArchive=buckets,
                checks="metadata-only", sqliteQuickCheck="ok")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("copy", type=Path, help="Separate, closed profile working copy")
    parser.add_argument("--original-home", required=True, help="Original absolute CODEX_HOME as recorded in the index")
    parser.add_argument("--project-id", help="Optional exact server project ID; kept local")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(scan(args.copy, args.original_home, args.project_id), indent=2))
        return 0
    except ps.SnapshotError as exc:
        print(str(exc), file=sys.stderr)
    except (OSError, ValueError, sqlite3.Error):
        print("Cannot check this copy. Verify the path, schema, permissions and database sidecars.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
