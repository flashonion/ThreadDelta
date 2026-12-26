"""Browse synthetic Codex memberships with no checklist, batch or expected IDs."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sqlite3
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import project_snapshot as ps
import recovery_members as members
import recovery_store as store
import test_recovery as fixtures


def files(home):
    return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in home.iterdir()}


def rows(project):
    return {row["id"]: row for row in project["rows"]}


class Browse(unittest.TestCase):
    def setUp(self):
        self.f = f = fixtures.Batch()
        self.addCleanup(f.doCleanups)
        f.setUp()
        f.plan.unlink()
        f.change(ps.ASSIGNMENTS, {"kept": f.new})

    def browse(self, titles=False):
        before = files(self.f.home)
        with patch.object(store, "connect", side_effect=AssertionError):
            result = members.browse(self.f.home, titles=titles)
        self.assertEqual(files(self.f.home), before)
        self.assertIs(result["titles"], titles)
        projects = result["projects"]
        self.assertEqual(len({p["key"] for p in projects}), len(projects))
        self.assertEqual(sum(p["kind"] == "unassigned" for p in projects), 1)
        for p in projects:
            self.assertEqual(len(rows(p)), len(p["rows"]))
        return result

    def test_three_members_across_sections_and_archive_then_one_moves(self):
        # Codex #69444. Group by project independently of pinning, section or cwd.
        f = self.f
        with fixtures.edit(f.s) as db:
            db.execute("ALTER TABLE threads ADD COLUMN thread_section_id TEXT")
            db.executemany("UPDATE threads SET thread_section_id=?,project_id='native',archived=? WHERE id=?",
                           [("pinned", 0, "one"), ("notes", 1, "two"), ("active", 0, "kept")])
            db.execute("UPDATE threads SET cwd=? WHERE id='two'", (str(f.base),))
        f.change(ps.ASSIGNMENTS, dict.fromkeys(["one", "two", "kept"], f.new))
        f.change(ps.PROJECTLESS, ["control"])
        result = self.browse()
        project, = [p for p in result["projects"] if p["kind"] == "paired"]
        found = rows(project)
        self.assertEqual(set(found), {"one", "two", "kept"})
        self.assertEqual({r["status"] for r in found.values()}, {"both"})
        self.assertIs(found["two"]["archived"], True)
        self.assertIs(found["one"]["archived"], False)
        self.assertEqual(found["two"]["cwd"], str(f.base))
        self.add_second()
        f.change(ps.ASSIGNMENTS, {"one": f.new, "kept": f.new, "two": dict(f.new, projectId="second")})
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET project_id='native2' WHERE id='two'")
        result = self.browse()
        groups = {p["name"]: rows(p) for p in result["projects"] if p["kind"] == "paired"}
        self.assertEqual(set(groups["Project"]), {"one", "kept"})
        self.assertEqual(set(groups["Other"]), {"two"})
        self.assertIs(groups["Other"]["two"]["archived"], True)

    def add_second(self):
        f = self.f
        other = dict(id="second", name="Other", rootPaths=[str(f.root)])
        f.change(ps.PROJECTS, dict(f.data[ps.PROJECTS], second=other))
        f.change(ps.MAPPING, {f.host: {"new": "native", "second": "native2"}})
        with fixtures.edit(f.s) as db:
            db.execute("INSERT INTO projects VALUES('native2','Other','{}')")
            db.execute("INSERT INTO project_roots VALUES('native2',?,0)", (str(f.root),))

    def test_title_column_read_only_on_explicit_request(self):
        connect = sqlite3.connect

        def without_titles(*args, **kwargs):
            db = connect(*args, **kwargs)
            db.set_authorizer(lambda action, table, column, *_: sqlite3.SQLITE_DENY
                              if (action, table, column) == (sqlite3.SQLITE_READ, "threads", "title")
                              else sqlite3.SQLITE_OK)
            return db

        with patch.object(sqlite3, "connect", without_titles):
            result = members.browse(self.f.home)
        self.assertFalse(result["titles"])
        self.assertNotIn("private title", str(result))
        self.assertTrue(all(r["title"] == "" for p in result["projects"] for r in p["rows"]))
        p, = [p for p in self.browse(titles=True)["projects"] if p["kind"] == "paired"]
        self.assertEqual(rows(p)["kept"]["title"], "private title")

    def test_one_sided_assignments_are_distinct_from_missing_rows(self):
        # Codex #69568. A move in Desktop can leave threads.project_id NULL.
        f = self.f
        f.change(ps.ASSIGNMENTS, dict.fromkeys(["kept", "one", "gone"], f.new))
        f.change(ps.PROJECTLESS, ["two", "control"])
        f.change(store.MIGRATION, {f.host: dict(projectsMigrated=True, threadAssignmentsMigrated=False,
                                                pendingThreadAssignmentIds=["one"])})
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET project_id='native' WHERE id='two'")
        result = self.browse()
        p, = [p for p in result["projects"] if p["kind"] == "paired"]
        found = rows(p)
        self.assertEqual({k: r["status"] for k, r in found.items()},
                         dict(kept="both", one="desktop_only", two="server_only", gone="missing"))
        self.assertIsNone(found["gone"]["archived"])
        self.assertIs(found["one"]["pending"], True)
        self.assertIs(found["two"]["pending"], False)
        free, = [p for p in result["projects"] if p["kind"] == "unassigned"]
        self.assertEqual(set(rows(free)), {"control"})
        self.assertEqual(rows(free)["control"]["status"], "unassigned")

    def test_empty_desktop_fifteen_server_projects_seven_pending(self):
        # Codex #70009. The server still holds five memberships. All five have
        # a Desktop projectless marker and a pending migration assignment.
        f = self.f
        ids = [f"row-{n}" for n in range(7)]
        f.change(ps.PROJECTS, {})
        f.change(ps.MAPPING, {f.host: {"retired": "unknown"}})
        f.change(ps.ASSIGNMENTS, {})
        f.change(ps.PROJECTLESS, ids)
        f.change(store.OWNER_MIGRATION + "owner", {f.host: dict(
            projectsMigrated=True, threadAssignmentsMigrated=False, pendingThreadAssignmentIds=ids)})
        with fixtures.edit(f.s) as db:
            db.execute("DELETE FROM threads")
            for n in range(1, 15):
                db.execute("INSERT INTO projects VALUES(?,?,'{}')", (f"s{n}", f"Project {n}"))
                db.execute("INSERT INTO project_roots VALUES(?,?,0)", (f"s{n}", str(f.root / str(n))))
            db.executemany("INSERT INTO threads VALUES(?,?,?,'cli',0,'owner',NULL,NULL)",
                           [(key, "native" if n < 5 else None, str(f.root)) for n, key in enumerate(ids)])
        result = self.browse()
        self.assertEqual((result["desktop"], result["server"], result["paired"], result["pending"]),
                         (0, 15, 0, 7))
        self.assertTrue(result["migrationIncomplete"])
        projects = [p for p in result["projects"] if p["kind"] == "server"]
        self.assertEqual(len(projects), 15)
        found = [r for p in projects for r in p["rows"]]
        self.assertCountEqual([r["id"] for r in found], ids[:5])
        self.assertTrue(all(r["status"] == "server_only" and r["pending"] for r in found))
        free, = [p for p in result["projects"] if p["kind"] == "unassigned"]
        self.assertEqual(set(rows(free)), set(ids[5:]))

    def test_contradictory_projects_each_flag_the_same_chat(self):
        self.add_second()
        with fixtures.edit(self.f.s) as db:
            db.execute("UPDATE threads SET project_id='native2' WHERE id='kept'")
        result = self.browse()
        self.assertEqual(result["paired"], 2)
        counts = members.totals(result)
        self.assertEqual(counts["distinctIDs"], 4)
        self.assertEqual(counts["counts"]["conflict"], 1)
        for p in result["projects"]:
            if p["kind"] == "paired":
                self.assertEqual(rows(p)["kept"]["status"], "conflict")
            else:
                self.assertNotIn("kept", rows(p))

    def test_same_name_and_folders_do_not_replace_a_unique_local_mapping(self):
        f = self.f
        for mapping in ({}, {"new": "native", "alias": "native"}):
            with self.subTest(mapping=mapping):
                f.change(ps.MAPPING, {f.host: mapping})
                result = self.browse()
                self.assertEqual(result["paired"], 0)
                self.assertCountEqual([p["kind"] for p in result["projects"]],
                                      ["desktop", "server", "unassigned"])

    def test_root_order_is_preserved(self):
        f = self.f
        paths = [str(f.root), str(f.base)]
        f.change(ps.PROJECTS, {"new": dict(f.data[ps.PROJECTS]["new"], rootPaths=paths)})
        with fixtures.edit(f.s) as db:
            db.execute("INSERT INTO project_roots VALUES('native',?,1)", (paths[1],))
        p, = [p for p in self.browse()["projects"] if p["kind"] == "paired"]
        self.assertEqual(p["roots"], paths)
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE project_roots SET position=1-position")
        self.assertEqual(self.browse()["paired"], 0)

    def test_cli_defaults_to_private_counts_and_details_are_opt_in(self):
        def cli(*flags):
            stream = StringIO()
            with redirect_stdout(stream):
                members.main([str(self.f.home), *flags])
            return json.loads(stream.getvalue())

        summary = cli()
        self.assertEqual(summary, members.totals(self.browse()))
        self.assertEqual(summary["counts"], {"both": 1, "unassigned": 3})
        for secret in ("private title", "kept", "Project", str(self.f.root)):
            self.assertNotIn(secret, str(summary))
        self.assertEqual(cli("--details"), self.browse())
        self.assertEqual(cli("--details", "--titles"), self.browse(titles=True))

    def test_remote_child_and_unknown_records_are_not_free_chats(self):
        f = self.f
        f.change(ps.HOSTS, {"two": "remote"})
        f.change(ps.PROJECTLESS, ["one", "two"])
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET attached_thread_parent_id='kept' WHERE id='one'")
        result = self.browse()
        unresolved, = [p for p in result["projects"] if p["kind"] == "unresolved"]
        self.assertEqual({r["id"]: r["status"] for r in unresolved["rows"]},
                         {"one": "blocked", "two": "blocked", "control": "conflict"})
        free, = [p for p in result["projects"] if p["kind"] == "unassigned"]
        self.assertFalse(free["rows"])

    def test_pending_flags_are_deduplicated_for_the_current_host(self):
        f = self.f
        f.change(store.MIGRATION, {f.host: {"pendingThreadAssignmentIds": ["one"]},
                                   "local:" + str(f.base): {"pendingThreadAssignmentIds": ["two"]}})
        f.change(store.OWNER_MIGRATION + "owner", {f.host: {"pendingThreadAssignmentIds": ["one"]}})
        f.change(store.WORKSPACE + "kept", {"pendingCoreUpdate": True})
        result = self.browse()
        self.assertEqual(result["pending"], 2)
        self.assertEqual({r["id"] for p in result["projects"] for r in p["rows"] if r["pending"]},
                         {"one", "kept"})

    def test_mixed_accounts_stop_before_returning_chats(self):
        with fixtures.edit(self.f.s) as db:
            db.execute("UPDATE threads SET creator_account_id='elsewhere' WHERE id='two'")
        self.assertRaises(store.RecoveryError, members.browse, self.f.home, True)

    def test_missing_catalog_with_only_host_information_and_mapping(self):
        f = self.f
        f.change(ps.HOSTS, {"one": "remote"})
        with fixtures.edit(f.d) as db:
            db.execute("DELETE FROM settings WHERE key IN (?,?,?)",
                       (ps.PROJECTS, ps.ASSIGNMENTS, ps.PROJECTLESS))
        result = self.browse()
        self.assertEqual((result["desktop"], result["server"], result["paired"]), (0, 1, 0))
        project, = [p for p in result["projects"] if p["kind"] == "server"]
        self.assertEqual(rows(project)["kept"]["status"], "server_only")
        unknown, = [p for p in result["projects"] if p["kind"] == "unresolved"]
        self.assertEqual(rows(unknown)["one"]["status"], "blocked")
        self.assertEqual(rows(unknown)["two"]["status"], "conflict")

    def test_cli_rejects_linked_profile_before_resolving(self):
        alias = self.f.base / "linked"
        try:
            alias.symlink_to(self.f.home, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        stream = StringIO()
        with redirect_stdout(stream), patch.object(sys, "stderr", StringIO()), self.assertRaises(SystemExit) as error:
            members.main([str(alias), "--details"])
        self.assertNotEqual(error.exception.code, 0)
        self.assertEqual(stream.getvalue(), "")

    def test_nonempty_journal_stops_inspection_without_mutation(self):
        f = self.f
        (f.home / (store.SERVER + "-wal")).write_bytes(b"unmerged")
        before = files(f.home)
        self.assertRaisesRegex(store.RecoveryError, "WAL", members.browse, f.home)
        self.assertEqual(files(f.home), before)


if __name__ == "__main__":
    unittest.main()
