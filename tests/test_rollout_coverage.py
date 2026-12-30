"""Counts-only rollout path coverage from synthetic closed copies."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import project_snapshot as ps
import recovery_home as locator
import rollout_coverage as coverage


class RolloutCoverage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.original = base / "original #1"
        self.copy = base / "isolated copy"
        self.copy.mkdir()
        self.db = self.copy / "state_5.sqlite"
        self.rows = []

    def row(self, tid, path, archive=0, project="project"):
        self.rows.append((tid, str(path) if path is not None else None, archive, project))

    def path(self, name, area="sessions", present=False, data=b"synthetic"):
        rel = Path(area) / name
        if present:
            target = self.copy / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        return self.original / rel

    def setup_db(self):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("CREATE TABLE threads (id TEXT PRIMARY KEY, rollout_path TEXT, "
                       "archived INTEGER, project_id TEXT COLLATE NOCASE)")
            db.executemany("INSERT INTO threads VALUES(?,?,?,?)", self.rows)

    def snapshot(self):
        return {str(p.relative_to(self.copy)): (p.read_bytes(), p.stat().st_mtime_ns)
                for p in self.copy.rglob("*") if p.is_file()}

    def test_228_rows_with_227_missing_indexed_paths(self):
        # #71763: preserve all 228 index rows in a new synthetic copy.
        for i in range(228):
            active = i < 70
            self.row(f"private-thread-{i}", self.path(
                f"rollout-{i}.jsonl", "sessions" if active else "archived_sessions",
                present=i == 69), int(not active))
        self.setup_db()
        before = self.snapshot()
        result = coverage.scan(self.copy, self.original)
        self.assertEqual(result["indexedRows"], 228)
        self.assertEqual(result["counts"]["presentAtIndexedPath"], 1)
        self.assertEqual(result["counts"]["absentAtIndexedPath"], 227)
        self.assertEqual(result["byArchive"]["archived"]["absentAtIndexedPath"], 158)
        self.assertEqual(result["byArchive"]["active"]["absentAtIndexedPath"], 69)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.original.exists())
        self.assertNotIn("private-thread-", json.dumps(result))
        self.assertNotIn(str(self.copy), json.dumps(result))

    def test_15_archived_project_rows_six_present_nine_unverified(self):
        # #71802: model six proven file paths and nine paths not verified.
        for i in range(15):
            path = self.path(f"{i}.jsonl", "archived_sessions", present=True) if i < 6 else None
            self.row(str(i), path, 1, "wsl-project")
        self.row("other", self.path("other.jsonl", present=True), 0, "OTHER")
        self.row("case-rival", self.path("rival.jsonl", present=True), 1, "WSL-PROJECT")
        self.setup_db()
        result = coverage.scan(self.copy, self.original, "wsl-project")
        self.assertEqual(result["indexedRows"], 15)
        self.assertEqual(result["byArchive"]["archived"]["presentAtIndexedPath"], 6)
        self.assertEqual(result["byArchive"]["archived"]["unverifiedPath"], 9)
        self.assertEqual(result["counts"]["absentAtIndexedPath"], 0)
        self.assertNotIn("wsl-project", json.dumps(result))
        self.assertEqual(coverage.scan(self.copy, self.original, "missing")["indexedRows"], 0)

    def test_wrong_paths_empty_compressed_and_shared(self):
        shared = self.path("shared.jsonl", present=True)
        self.row("one", shared)
        self.row("two", shared, 1, "another")
        self.row("compressed", self.path("compressed.jsonl.zst", present=True))
        self.row("empty", self.path("empty.jsonl", present=True, data=b""))
        self.row("foreign", self.original.parent / "outside" / "hidden.jsonl")
        self.row("relative", "sessions/relative.jsonl")
        self.row("parent", self.original / "sessions" / ".." / "archive.jsonl")
        self.row("unsupported", self.original / "sessions" / "index.sqlite")
        self.row("unknown", self.path("no-archive-flag.jsonl", present=True), None)
        # The same file name exists elsewhere, but not at the recorded path.
        self.row("relocated", self.path("moved.jsonl"))
        self.path("moved.jsonl", "archived_sessions", present=True)
        self.setup_db()
        result = coverage.scan(self.copy, self.original, "project")
        self.assertEqual(result["counts"], dict(presentAtIndexedPath=2, absentAtIndexedPath=1,
                                               unverifiedPath=4, unusableAtIndexedPath=1,
                                               sharedIndexedPath=1))
        self.assertEqual(result["byArchive"]["archiveUnknown"]["presentAtIndexedPath"], 1)

    def test_linked_paths_not_followed(self):
        outside = self.copy.parent / "outside"
        outside.mkdir()
        (outside / "secret.jsonl").write_bytes(b"private")
        sessions = self.copy / "sessions"
        try:
            sessions.symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("Symlink creation unavailable")
        self.row("secret", self.original / "sessions" / "secret.jsonl")
        self.setup_db()
        ordinary = locator._ordinary
        calls = []

        def guard(path, **kwargs):
            calls.append(path)
            if path == sessions / "secret.jsonl":
                self.fail("Followed a directory symlink")
            return ordinary(path, **kwargs)

        with patch.object(locator, "_ordinary", side_effect=guard):
            result = coverage.scan(self.copy, self.original)
        self.assertEqual(result["counts"]["unusableAtIndexedPath"], 1)
        self.assertIn(sessions, calls)

    def test_no_archive_column_and_nonempty_sidecar(self):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("CREATE TABLE threads (id TEXT, rollout_path TEXT)")
            db.execute("INSERT INTO threads VALUES (?,?)", ("one", str(self.path("a.jsonl", present=True))))
        self.assertEqual(coverage.scan(self.copy, self.original)["byArchive"]["archiveUnknown"]
                         ["presentAtIndexedPath"], 1)
        with self.assertRaises(ps.SnapshotError):
            coverage.scan(self.copy, self.original, "one")
        sidecar = self.db.with_name(self.db.name + "-wal")
        sidecar.write_bytes(b"uncheckpointed")
        with self.assertRaises(ps.SnapshotError):
            coverage.scan(self.copy, self.original)
        self.assertEqual(sidecar.read_bytes(), b"uncheckpointed")

    @unittest.skipUnless(os.name == "nt", "Native Windows path syntax")
    def test_windows_extended_drive_path(self):
        raw = self.path("one.jsonl", present=True)
        self.row("one", "\\\\?\\" + str(raw))
        self.row("unc", r"\\server\share\sessions\two.jsonl")
        self.setup_db()
        result = coverage.scan(self.copy, self.original)
        self.assertEqual(result["counts"]["presentAtIndexedPath"], 1)
        self.assertEqual(result["counts"]["unverifiedPath"], 1)

    def test_cli_output_and_errors_are_counts_only(self):
        self.row("local-private-id", self.path("private-name.jsonl", present=True))
        self.setup_db()
        cmd = [sys.executable, "-B", str(ROOT / "rollout_coverage.py"), str(self.copy), "--original-home"]
        result = subprocess.run([*cmd, str(self.original)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["indexedRows"], 1)
        self.assertNotIn("private", result.stdout)
        self.assertEqual(result.stderr, "")
        result = subprocess.run([*cmd, str(self.copy)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertNotIn(str(self.copy), result.stderr)


if __name__ == "__main__":
    unittest.main()
