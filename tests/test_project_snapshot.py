"""Offline project extraction using synthetic state only."""

from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import project_snapshot as ps


def legacy():
    return {
        ps.PROJECTS: {
            "prior": {
                "id": "prior", "name": "Delta 案例", "rootPaths": [r"C:\Work\repo"],
                "chatGptBacking": {"id": "private-cloud-id"},
            }
        },
        ps.ASSIGNMENTS: {
            "a": {"projectKind": "local", "projectId": "prior"},
            "b": {"projectKind": "remote", "projectId": "private-remote-id"},
            "c": None,
        },
        ps.PROJECTLESS: ["c"],
        ps.MAPPING: {
            "local:/private-home/1": {"prior": "server-1"},
            "local:/private-home/2": {"prior": "server-2"},
            "ssh:private-host": {"prior": "private-server"},
        },
        ps.HOSTS: {"a": "local", "b": "private-remote", "c": "durable"},
        "prompt-history": ["private-text"],
    }


def desktop_db(path, payload):
    with closing(sqlite3.connect(path)) as db:
        db.execute("""CREATE TABLE settings (
            scope TEXT, key TEXT, value TEXT, PRIMARY KEY (scope, key)
        ) WITHOUT ROWID""")
        db.executemany("INSERT INTO settings VALUES ('global', ?, ?)",
                       [(k, json.dumps(v)) for k, v in payload.items()])
        db.execute("INSERT INTO settings VALUES ('account', ?, 'invalid')", (ps.PROJECTS,))
        db.execute("INSERT INTO settings VALUES ('global', 'unrelated', 'invalid')")
        db.commit()


def server_db(path):
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT, metadata TEXT);
            CREATE TABLE project_roots (project_id TEXT, position INTEGER, path TEXT);
            CREATE TABLE threads (
                id TEXT PRIMARY KEY, project_id TEXT, cwd TEXT, archived INTEGER,
                source TEXT, attached_thread_parent_id TEXT, creator_user_id TEXT,
                creator_account_id TEXT, title TEXT, first_user_message TEXT
            );
            INSERT INTO projects VALUES ('server-1', 'Delta', '{}');
            INSERT INTO projects VALUES (
                'server-2', 'Other', '{"retiredChatGptBacking":{"id":"private-backing"}}'
            );
            INSERT INTO project_roots VALUES
                ('server-1', 1, '/work/b'), ('server-1', 0, '/work/a');
            INSERT INTO threads VALUES
                ('a','server-1','/work/a',0,'cli',NULL,'private-u1','private-a','private-title','private-message'),
                ('b',NULL,'/work/b',1,'{"subagent":{"thread_spawn":{}}}',NULL,'private-u1','private-a','B','x'),
                ('c',NULL,'/work/c',0,'appServer','a','private-u2','private-a','C','x'),
                ('d',NULL,'/work/d',0,'cli',NULL,NULL,NULL,'D','x');
        """)


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.folder = self.base / "offline #1 会话"
        self.folder.mkdir()
        self.server = self.folder / "state_5.sqlite"
        self.desktop = self.folder / ".codex-global-state.sqlite"
        self.old = self.folder / ".codex-global-state.json"
        self.output = self.base / "out.json"

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "project_snapshot.py"), str(self.folder),
             "-o", str(self.output), *args],
            text=True, capture_output=True,
        )

    def test_desktop_json_and_redaction(self):
        self.old.write_text(json.dumps(legacy()))
        raw = ps.snapshot(self.folder)
        self.assertNotIn("private-", json.dumps(raw))
        self.assertEqual(raw["format"], "ThreadDelta/projects-1")
        self.assertIsNone(raw["server"])
        data = raw["desktop"]
        self.assertTrue(data[ps.PROJECTS]["prior"]["linked"])
        self.assertEqual(data[ps.ASSIGNMENTS]["a"]["projectId"], "prior")
        self.assertEqual(data[ps.ASSIGNMENTS]["b"], {"projectKind": "other", "projectId": None})
        self.assertIsNone(data[ps.ASSIGNMENTS]["c"])
        self.assertEqual(data[ps.PROJECTLESS], ["c"])
        self.assertEqual(data[ps.HOSTS], {"a": "local", "b": "other", "c": "other"})
        self.assertEqual(data[ps.MAPPING], {
            "local:1": {"prior": "server-1"}, "local:2": {"prior": "server-2"}
        })

    def test_snapshot_round_trip_preserves_remote_and_retired_evidence(self):
        state = legacy()
        state[ps.PROJECTS]["prior"].update(hostId="private-host", deletedAt=41)
        state[ps.ASSIGNMENTS]["a"]["hostId"] = "private-remote"
        desktop_db(self.desktop, state)
        clean = ps.snapshot(self.folder)["desktop"]
        self.assertNotIn("private-", json.dumps(clean))
        self.assertEqual(clean[ps.PROJECTS]["prior"]["hostId"], "other")
        self.assertTrue(clean[ps.PROJECTS]["prior"]["inactive"])
        self.assertEqual(clean[ps.ASSIGNMENTS]["a"]["hostId"], "other")
        self.assertEqual(ps.desktop_data(clean), clean)

    def test_server_metadata_only_preserves_redacted_flags(self):
        server_db(self.server)
        with closing(sqlite3.connect(self.server)) as db, db:
            meta = dict(retired=True, linked=True, hostId="private-host")
            db.execute("UPDATE projects SET metadata=? WHERE id='server-1'", (json.dumps(meta),))
        item = ps.snapshot(self.folder)["server"]["projects"][0]
        self.assertTrue(item["linked"] and item["inactive"])
        self.assertEqual(item["hostId"], "other")
        self.assertNotIn("private-", json.dumps(item))

    def test_sqlite_only_no_side_effects_and_no_leak(self):
        desktop_db(self.desktop, legacy())
        server_db(self.server)

        def inputs():
            return {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in self.folder.iterdir()}

        before = inputs()
        result = self.cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before, inputs())
        self.assertNotIn("private-", self.output.read_text() + result.stdout + result.stderr)
        if os.name == "posix":
            self.assertEqual(self.output.stat().st_mode & 0o077, 0)
        data = json.loads(self.output.read_text())
        self.assertEqual(data["desktop"], ps.desktop_data(legacy()))
        projects = data["server"]["projects"]
        self.assertEqual(projects[0]["rootPaths"], ["/work/a", "/work/b"])
        self.assertEqual([p["linked"] for p in projects], [False, True])
        rows = data["server"]["threads"]
        self.assertEqual([r["child"] for r in rows], [False, True, True, False])
        self.assertEqual([r["owner"] for r in rows], ["1", "1", "2", None])
        self.assertEqual(rows[0]["projectId"], "server-1")
        self.assertTrue(rows[1]["archived"])
        self.assertIsNone(rows[1]["projectId"])
        self.assertNotIn("title", rows[0])

    def test_renamed_files_and_optional_titles(self):
        saved = self.base / "desktop.json.bak"
        saved.write_text(json.dumps(legacy()))
        other = self.base / "other.sqlite"
        server_db(other)
        result = self.cli("--state", str(other), "--global-state", str(saved), "--titles")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(self.output.read_text())
        self.assertEqual(data["server"]["threads"][0]["title"], "private-title")
        self.assertNotIn("private-message", self.output.read_text())
        self.assertTrue(data["desktop"][ps.PROJECTS]["prior"]["linked"])

    def test_native_cloud_metadata_and_internal_threads(self):
        server_db(self.server)
        with closing(sqlite3.connect(self.server)) as db:
            db.execute("ALTER TABLE threads ADD COLUMN thread_source TEXT")
            for tid, source in zip("abcd", ["user", "subagent", "guardian_review", "memory_consolidation"]):
                db.execute("UPDATE threads SET attached_thread_parent_id=NULL, source='cli', "
                           "thread_source=? WHERE id=?", (source, tid))
            meta = {"codex.chatGptBacking": {"id": "unexported"}}
            db.execute("UPDATE projects SET metadata=?", (json.dumps(meta),))
            db.commit()
        data = ps.snapshot(self.folder)["server"]
        self.assertNotIn("unexported", json.dumps(data))
        self.assertTrue(all(p["linked"] for p in data["projects"]))
        self.assertEqual([r["child"] for r in data["threads"]], [False, True, True, True])

    def test_existing_output_is_untouched(self):
        server_db(self.server)
        self.assertIsNone(ps.snapshot(self.folder)["desktop"])
        self.output.write_text("untouched")
        self.assertNotEqual(self.cli().returncode, 0)
        self.assertEqual(self.output.read_text(), "untouched")

    def test_sqlite_precedence_without_silent_fallback(self):
        self.old.write_text(json.dumps(legacy()))
        current = {ps.PROJECTLESS: ["u", "v"]}
        desktop_db(self.desktop, current)
        self.assertEqual(ps.snapshot(self.folder)["desktop"], current)
        self.desktop.write_bytes(b"invalid")
        with self.assertRaises(ps.SnapshotError):
            ps.snapshot(self.folder)
        self.assertTrue(ps.snapshot(self.folder, global_state=self.old)["desktop"][ps.PROJECTS])

    def test_missing_columns_and_views_are_rejected(self):
        with closing(sqlite3.connect(self.server)) as db:
            db.execute("CREATE TABLE threads(id TEXT,cwd TEXT)")
        with self.assertRaisesRegex(ps.SnapshotError, "schema"):
            ps.snapshot(self.folder)
        self.server.unlink()
        with closing(sqlite3.connect(self.desktop)) as db:
            db.execute("CREATE VIEW settings AS SELECT 'global' AS scope, 'a' AS key, 'b' AS value")
        with self.assertRaisesRegex(ps.SnapshotError, "ordinary"):
            ps.snapshot(self.folder)

    def test_unknown_old_and_corrupt_snapshots(self):
        for raw in ["{}", '{"local-projects":{},"local-projects":{}}', '{"local-projects":[]}',
                    '{"thread-project-assignments":{"a":false}}', '{"projectless-thread-ids":[1]}',
                    '{"local-projects":{"a":{"id":"b","rootPaths":[]}}}', "private-secret"]:
            with self.subTest(raw=raw):
                self.old.write_text(raw)
                result = self.cli()
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.output.exists())
                self.assertNotIn("private-secret", result.stderr)

    def test_wal_and_journal(self):
        server_db(self.server)
        desktop_db(self.desktop, legacy())
        for path in (self.server, self.desktop):
            for suffix in ("-wal", "-journal"):
                extra = path.with_name(path.name + suffix)
                extra.write_bytes(b"uncommitted")
                with self.assertRaisesRegex(ps.SnapshotError, "WAL"):
                    ps.snapshot(self.folder)
                self.assertEqual(extra.read_bytes(), b"uncommitted")
                extra.unlink()

    def test_incident_shape_no_inferred_membership(self):
        # 41 detached markers, with only 39 thread rows. Keep them independent.
        ids = [f"id-{i}" for i in range(41)]
        desktop_db(self.desktop, {ps.PROJECTS: {}, ps.PROJECTLESS: ids})
        with closing(sqlite3.connect(self.server)) as db:
            db.executescript("""
                CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT);
                CREATE TABLE project_roots (project_id TEXT, position INTEGER, path TEXT);
                CREATE TABLE threads (id TEXT PRIMARY KEY, cwd TEXT, project_id TEXT);
            """)
            db.executemany("INSERT INTO threads VALUES (?, '/work', NULL)", [(i,) for i in ids[:39]])
            db.commit()
        data = ps.snapshot(self.folder)
        self.assertEqual(len(data["desktop"][ps.PROJECTLESS]), 41)
        self.assertNotIn(ps.ASSIGNMENTS, data["desktop"])
        self.assertIs(data["server"]["archiveAvailable"], False)
        self.assertEqual(len(data["server"]["threads"]), 39)
        self.assertTrue(all(t["projectId"] is None for t in data["server"]["threads"]))


if __name__ == "__main__":
    unittest.main()
