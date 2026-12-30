"""Profile-wide checks on disposable Codex stores, with and without a baseline."""
from collections import Counter
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import project_snapshot as ps
import recovery_health as health
import recovery_store as store
from recovery_demo import sample_profile
import test_recovery as fixtures
from test_recovery_members import files


class Health(unittest.TestCase):
    def setUp(self):
        self.f = f = fixtures.Batch()
        self.addCleanup(f.doCleanups)
        f.setUp()
        f.change(ps.ASSIGNMENTS, {"kept": f.new})
        self.baseline = f.base / "earlier.json"

    def scan(self, home, baseline=None):
        def state():
            # Include nested ordinary fixture files, without trying to read a
            # directory as a byte stream.
            return {str(p.relative_to(home)): (p.read_bytes(), p.stat().st_mtime_ns)
                    for p in home.rglob("*") if p.is_file() and not p.is_symlink()}
        before = state()
        with patch.object(store, "connect", side_effect=AssertionError("Opened the recovery connection")):
            report = health.scan(home, baseline)
        self.assertEqual(state(), before)
        summary, findings = report["summary"], report["findings"]
        self.assertEqual(summary["compared"], baseline is not None)
        self.assertEqual(summary["counts"], dict(Counter(r["code"] for r in findings)))
        self.assertEqual(summary["affected"], len({r["id"] for r in findings if r["id"]}))
        self.assertNotIn("private title", str(report))
        self.assertNotIn(str(home.parent), str(summary))
        for row in findings:
            self.assertIsInstance(row["roots"], list)
            self.assertIsInstance(row["id"], str)
            self.assertIsInstance(row["project"], str)
            self.assertIsInstance(row["other"], str)
        return summary, findings

    def save(self):
        self.baseline.write_text(store.encode(ps.snapshot(self.f.home, titles=True)), encoding="utf-8")

    def second(self):
        f = self.f
        other = f.base / "Second"
        other.mkdir()
        f.change(ps.PROJECTS, dict(f.data[ps.PROJECTS],
                                   second=dict(id="second", name="Project", rootPaths=[str(other)])))
        f.change(ps.MAPPING, {f.host: {"new": "native", "second": "second-server"}})
        with fixtures.edit(f.s) as db:
            db.execute("INSERT INTO projects VALUES('second-server','Project','{}')")
            db.execute("INSERT INTO project_roots VALUES('second-server',?,0)", (str(other),))

    def test_39_former_members_among_41_unassigned(self):
        # Both current stores agree that these are projectless. Only a prior
        # inventory distinguishes the 39 lost memberships from the two controls.
        with sample_profile(missing=True) as (home, _, earlier, ids, controls):
            original = ps.decode(earlier.read_bytes())
            link = original[ps.ASSIGNMENTS][ids[0]]
            original[ps.ASSIGNMENTS] = dict.fromkeys(ids, link)
            earlier.write_text(store.encode(original), encoding="utf-8")
            now, items = self.scan(home)
            self.assertEqual((now["total"], items), (41, []))
            summary, findings = self.scan(home, earlier)
            self.assertEqual(summary["counts"], {"project_missing": 1, "lost": 39})
            self.assertEqual((summary["expected"], summary["unchanged"], summary["affected"]), (39, 0, 39))
            self.assertCountEqual([r["id"] for r in findings if r["code"] == "lost"], ids)
            for private in controls:
                self.assertNotIn(private, str(findings))

    def test_working_directory_hints_alone_cannot_prove_prior_membership(self):
        # This earlier JSON names only 21 of 39 chats with the same cwd.
        with sample_profile(missing=True) as (home, _, earlier, ids, _):
            summary, findings = self.scan(home, earlier)
            self.assertEqual((summary["expected"], summary["affected"]), (21, 21))
            self.assertCountEqual([r["id"] for r in findings if r["code"] == "lost"], ids[:21])

    def test_14_restored_members_with_missing_desktop_order_reference(self):
        # Model the reported 14-survivor incident: both registries and all
        # memberships have been restored, but a retired sidebar reference remains.
        f = self.f
        self.second()
        catalog = dict(f.settings()[ps.PROJECTS],
                       second=dict(id="second", name="Control", rootPaths=[str(f.base / "Second")]))
        f.change(ps.PROJECTS, catalog)
        ids = [f"recovered-{i}" for i in range(14)]
        links = dict(dict.fromkeys(ids, f.new), kept=dict(f.new, projectId="second"))
        f.change(ps.ASSIGNMENTS, links)
        f.change(ps.PROJECTLESS, [])
        with fixtures.edit(f.s) as db:
            db.execute("DELETE FROM threads WHERE id!='kept'")
            db.execute("UPDATE threads SET project_id='second-server' WHERE id='kept'")
            db.executemany("INSERT INTO threads VALUES(?, 'native', ?, 'cli', 0, 'owner', NULL, 'private title')",
                           [(tid, str(f.root)) for tid in ids])
        self.save()
        # Thirteen explicit markers, one surviving row with neither link nor marker.
        f.change(ps.PROJECTS, {"second": catalog["second"]})
        f.change(ps.ASSIGNMENTS, {"kept": links["kept"]})
        f.change(ps.PROJECTLESS, ids[:13])
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET project_id=NULL WHERE project_id='native'")
            db.execute("DELETE FROM project_roots WHERE project_id='native'")
            db.execute("DELETE FROM projects WHERE id='native'")
        summary, findings = self.scan(f.home, self.baseline)
        self.assertEqual(summary["counts"], {"project_missing": 1, "lost": 13, "conflict": 1})
        self.assertEqual((summary["total"], summary["affected"], summary["unchanged"]), (15, 14, 1))
        self.assertCountEqual([r["id"] for r in findings if r["id"]], ids)
        # Restore both local registries and members, with the old order reference.
        f.change(ps.PROJECTS, catalog)
        f.change(ps.ASSIGNMENTS, links)
        f.change(ps.PROJECTLESS, [])
        with fixtures.edit(f.s) as db:
            db.execute("INSERT INTO projects VALUES('native','Project','{}')")
            db.execute("INSERT INTO project_roots VALUES('native',?,0)", (str(f.root),))
            db.executemany("UPDATE threads SET project_id='native' WHERE id=?", [(tid,) for tid in ids])
        f.change("project-order", ["retired-cloud-private", "second"])
        summary, findings = self.scan(f.home, self.baseline)
        self.assertEqual((summary["expected"], summary["unchanged"], summary["affected"]), (15, 15, 0))
        self.assertEqual(summary["counts"], {"sidebar_order_missing": 1})
        self.assertEqual(findings[0]["project"], "Project")
        self.assertNotIn("retired-cloud-private", str(findings))
        f.change("project-order", ["new", "second", "cloud-private"])
        summary, findings = self.scan(f.home, self.baseline)
        self.assertEqual((summary["unchanged"], findings), (15, []))

    def test_project_order_duplicate_missing_and_unknown_shape(self):
        f = self.f
        for value, expected in (
            (["new", "new"], {"sidebar_order_duplicate": 1}),
            ([], {"sidebar_order_missing": 1}),
            (["new", "unrelated-cloud-id"], {}),
            ({"local": ["new"]}, {"sidebar_order_unreadable": 1}),
            (["new", None], {"sidebar_order_unreadable": 1}),
        ):
            with self.subTest(value=value):
                f.change("project-order", value)
                summary, findings = self.scan(f.home)
                self.assertEqual(summary["counts"], expected)
                self.assertEqual(summary["affected"], 0)
                self.assertNotIn("unrelated-cloud-id", str(findings))
        with fixtures.edit(f.d) as db:
            db.execute("DELETE FROM settings WHERE key='project-order'")
        summary, findings = self.scan(f.home)
        self.assertEqual(findings, [])

    def test_order_reminder_skips_linked_inactive_and_unpaired_projects(self):
        f = self.f
        f.change("project-order", [])
        item = f.data[ps.PROJECTS]["new"]
        for altered in (dict(item, chatGptBacking={"id": "cloud-private"}),
                        dict(item, retired=True)):
            f.change(ps.PROJECTS, {"new": altered})
            summary, _ = self.scan(f.home)
            self.assertNotIn("sidebar_order_missing", summary["counts"])
        f.change(ps.PROJECTS, {"new": item})
        f.change(ps.MAPPING, {f.host: {}})
        summary, _ = self.scan(f.home)
        self.assertNotIn("sidebar_order_missing", summary["counts"])

    def test_duplicate_retired_records_count_once_and_exclude_private_values(self):
        f = self.f
        folder = f.home / "project-chatgpt-provisioning"
        folder.mkdir()
        common = dict(localProjectId="new", state="retired", projectId="private-cloud",
                      accountId="private-account", userId="private-user")
        for name, record in (
            ("one.json", common), ("two.json", common),
            ("other.json", dict(common, localProjectId="different")),
            ("active.json", dict(common, state="active")),
        ):
            (folder / name).write_text(store.encode(record), encoding="utf-8")
        summary, findings = self.scan(f.home)
        self.assertEqual(summary["counts"], {"retired_provisioning": 1})
        self.assertEqual(summary["affected"], 0)
        self.assertEqual(findings[0]["project"], "Project")
        for token in ("private-cloud", "private-account", "private-user", "one.json", "two.json"):
            self.assertNotIn(token, str(findings))
            self.assertNotIn(token, str(summary))
        # Unsupported input cannot hide the positive finding or block the other checks.
        (folder / "bad.json").write_text("{invalid", encoding="utf-8")
        (folder / "bad-shape.json").write_text(store.encode(dict(common, projectId=None)), encoding="utf-8")
        (folder / "too-big.json").write_bytes(b" " * 65537)
        summary, _ = self.scan(f.home)
        self.assertEqual(summary["counts"], {"retired_provisioning": 1, "provisioning_unreadable": 1})
        # A replacement with a new ID must not be associated with old records.
        for p in folder.iterdir():
            p.unlink()
        (folder / "old.json").write_text(store.encode(dict(common, localProjectId="old")), encoding="utf-8")
        summary, findings = self.scan(f.home)
        self.assertEqual(findings, [])

    def retained_identity_fixture(self):
        """Two exact surviving references to an unregistered synthetic pair."""
        f = self.f
        did, sid = "lost-local", "lost-native"
        f.change(ps.MAPPING, {f.host: {"new": "native", did: sid}})
        with fixtures.edit(f.s) as db:
            db.execute("CREATE TABLE project_idempotency_keys(key TEXT PRIMARY KEY, project_id TEXT, created_at_ms INTEGER)")
            db.execute("INSERT INTO project_idempotency_keys VALUES(?,?,1)", (did, sid))
        return did, sid

    def test_correlated_retained_identity_after_11_chat_loss(self):
        # Model the public report's surviving identity evidence, without
        # pretending the current folder or those IDs prove past chat membership.
        f = self.f
        did, sid = self.retained_identity_fixture()
        ids = [f"formerly-assigned-{i:02}" for i in range(11)]
        with fixtures.edit(f.s) as db:
            db.executemany("INSERT INTO threads VALUES(?,NULL,?,'cli',?,'owner',NULL,'private title')",
                           [(tid, str(f.root), int(i == 10)) for i, tid in enumerate(ids)])
        f.change(ps.PROJECTLESS, f.free + ids)
        summary, rows = self.scan(f.home)
        self.assertEqual(summary["counts"], {"retained_identity": 1})
        self.assertEqual(summary["affected"], 0)
        self.assertEqual(rows, [dict(code="retained_identity", id="", project=did, roots=[], other=sid)])
        self.assertNotIn(did, str(summary))
        self.assertNotIn(sid, str(summary))
        self.assertTrue(all(tid not in str(rows) for tid in ids))

        folder = f.home / "project-chatgpt-provisioning"
        folder.mkdir()
        record = dict(localProjectId=did, state="retired", projectId="private-cloud", accountId="private-account")
        for filename in ("one.json", "two.json"):
            (folder / filename).write_text(store.encode(record), encoding="utf-8")
        summary, rows = self.scan(f.home)
        self.assertEqual(summary["counts"], {"retained_identity_retired": 1})
        self.assertEqual(summary["affected"], 0)
        self.assertEqual(rows[0]["project"], did)
        self.assertNotIn("private-cloud", str(rows))
        self.assertNotIn("private-account", str(rows))

        # A genuine earlier list lets the health check identify actual losses.
        earlier = dict(id=did, name="Previously registered", rootPaths=[str(f.root)])
        links = {tid: dict(projectKind="local", projectId=did) for tid in ids}
        self.baseline.write_text(store.encode({ps.PROJECTS: {did: earlier}, ps.ASSIGNMENTS: links,
                                              ps.MAPPING: {f.host: {did: sid}}}), encoding="utf-8")
        summary, rows = self.scan(f.home, self.baseline)
        self.assertEqual(summary["counts"], {"project_missing": 1, "lost": 11, "retained_identity_retired": 1})
        self.assertEqual((summary["expected"], summary["affected"]), (11, 11))
        self.assertCountEqual([row["id"] for row in rows if row["id"]], ids)

        # If the original identity is independently repaired, check both sides
        # and report the old provisioning reference against the active project.
        f.change(ps.PROJECTS, dict(f.data[ps.PROJECTS], **{did: earlier}))
        f.change(ps.ASSIGNMENTS, dict({"kept": f.new}, **links))
        f.change(ps.PROJECTLESS, f.free)
        with fixtures.edit(f.s) as db:
            db.execute("INSERT INTO projects VALUES(?,?, '{}')", (sid, earlier["name"]))
            db.execute("INSERT INTO project_roots VALUES(?,?,0)", (sid, str(f.root)))
            db.executemany("UPDATE threads SET project_id=? WHERE id=?", [(sid, tid) for tid in ids])
        summary, rows = self.scan(f.home, self.baseline)
        self.assertEqual(summary["counts"], {"retired_provisioning": 1})
        self.assertEqual((summary["unchanged"], summary["affected"]), (11, 0))

    def test_identity_clue_requires_exact_unique_pair_and_both_catalogs(self):
        f = self.f
        did, sid = self.retained_identity_fixture()

        def expect_absent():
            summary, _ = self.scan(f.home)
            self.assertNotIn("retained_identity", summary["counts"])
            self.assertNotIn("retained_identity_retired", summary["counts"])

        f.change(ps.MAPPING, {f.host: {"new": "native", did: sid},
                              "local:" + str(f.base / "other-profile"): {"another": sid}})
        expect_absent()
        f.change(ps.MAPPING, {f.host: {"new": "native", did: sid}})
        with fixtures.edit(f.s) as db:
            db.execute("INSERT INTO project_idempotency_keys VALUES('other',?,2)", (sid,))
        expect_absent()
        with fixtures.edit(f.s) as db:
            db.execute("DELETE FROM project_idempotency_keys WHERE key='other'")
            db.execute("INSERT INTO project_idempotency_keys VALUES('case-variant',?,3)", (sid.upper(),))
        expect_absent()
        with fixtures.edit(f.s) as db:
            db.execute("DELETE FROM project_idempotency_keys WHERE key='case-variant'")
            db.execute("INSERT INTO project_roots VALUES(?,?,0)", (sid, str(f.root)))
        expect_absent()
        with fixtures.edit(f.s) as db:
            db.execute("DELETE FROM project_roots WHERE project_id=?", (sid,))
            db.execute("UPDATE project_idempotency_keys SET project_id='different' WHERE key=?", (did,))
        expect_absent()
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE project_idempotency_keys SET project_id=? WHERE key=?", (sid, did))
        with fixtures.edit(f.d) as db:
            db.execute("DELETE FROM settings WHERE scope='global' AND key=?", (ps.PROJECTS,))
        expect_absent()
        f.change(ps.PROJECTS, f.data[ps.PROJECTS])
        self.assertIn("retained_identity", self.scan(f.home)[0]["counts"])
        with fixtures.edit(f.s) as db:
            db.execute("DROP TABLE project_idempotency_keys")
        expect_absent()

    def test_unchanged_archive_and_ordinary_unassigned_are_not_losses(self):
        f = self.f
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET archived=1 WHERE id IN ('kept','control')")
        self.save()
        for baseline in (None, self.baseline):
            summary, findings = self.scan(f.home, baseline)
            self.assertEqual((summary["desktop"], summary["server"], summary["paired"]), (1, 1, 1))
            self.assertEqual((summary["total"], summary["affected"], findings), (4, 0, []))
            self.assertEqual(summary["unchanged"], int(baseline is not None))

    def test_same_name_swap_preserves_every_count_but_changes_two_memberships(self):
        f = self.f
        self.second()
        other = dict(f.new, projectId="second")
        f.change(ps.ASSIGNMENTS, {"kept": f.new, "two": other})
        f.change(ps.PROJECTLESS, ["one", "control"])
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET project_id='second-server' WHERE id='two'")
        self.save()
        f.change(ps.ASSIGNMENTS, {"two": f.new, "kept": other})
        with fixtures.edit(f.s) as db:
            db.executemany("UPDATE threads SET project_id=? WHERE id=?",
                           [("second-server", "kept"), ("native", "two")])
        summary, findings = self.scan(f.home, self.baseline)
        self.assertEqual((summary["total"], summary["expected"], summary["unchanged"]), (4, 2, 0))
        self.assertEqual(summary["counts"], {"moved": 2, "name_collision": 1})
        findings = [r for r in findings if r["id"]]
        self.assertCountEqual([r["id"] for r in findings], ["two", "kept"])
        self.assertEqual(len({tuple(r["roots"]) for r in findings}), 2)

    def test_same_name_reminder_needs_no_baseline_and_flags_no_chat(self):
        self.second()
        f = self.f
        summary, findings = self.scan(f.home)
        self.assertEqual(summary["counts"], {"name_collision": 1})
        self.assertEqual(summary["affected"], 0)
        hint, = findings
        self.assertEqual(hint["id"], "")
        self.assertIn(str(f.root), hint["roots"])
        self.assertIn(str(f.base / "Second"), hint["other"])
        self.assertNotIn("Project", str(summary))

    def test_equal_folder_sets_and_inactive_projects_are_excluded(self):
        self.second()
        f = self.f
        a, b = str(f.root), str(f.base / "Second")
        left = dict(id="new", name="Atlas", rootPaths=[a, b])
        right = dict(id="second", name=" ATLAS ", rootPaths=[b, a])
        for item, count in ((right, 0), (dict(right, rootPaths=[b]), 1),
                            (dict(right, rootPaths=[b], retired=True), 0),
                            (dict(right, rootPaths=[b], hostId="remote"), 0)):
            f.change(ps.PROJECTS, {"new": left, "second": item})
            summary, _ = self.scan(f.home)
            self.assertEqual(summary["counts"].get("name_collision", 0), count)

    def test_deleted_row_is_distinct_from_detached_membership(self):
        f = self.f
        self.save()
        f.change(ps.ASSIGNMENTS, {})
        with fixtures.edit(f.s) as db:
            db.execute("DELETE FROM threads WHERE id='kept'")
        summary, findings = self.scan(f.home, self.baseline)
        self.assertEqual(summary["counts"], {"missing": 1})
        self.assertEqual((summary["total"], findings[0]["id"]), (3, "kept"))

    def test_changed_root_does_not_mean_a_missing_project(self):
        f = self.f
        self.save()
        new = str(f.base / "other-folder")
        f.change(ps.PROJECTS, {"new": dict(f.data[ps.PROJECTS]["new"], rootPaths=[new])})
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE project_roots SET path=?", (new,))
        summary, _ = self.scan(f.home, self.baseline)
        self.assertEqual(summary["counts"].get("roots_changed"), 1)
        self.assertNotIn("project_missing", summary["counts"])
        self.assertNotIn("lost", summary["counts"])

    def test_migration_and_one_sided_links_count_distinct_chats(self):
        f = self.f
        f.change(ps.ASSIGNMENTS, {"kept": f.new, "one": f.new})
        f.change(ps.PROJECTLESS, ["two", "control"])
        f.change(store.MIGRATION, {f.host: dict(threadAssignmentsMigrated=False,
                                                pendingThreadAssignmentIds=["one", "two"])})
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET project_id='native' WHERE id='two'")
        summary, findings = self.scan(f.home)
        self.assertEqual(summary["affected"], 2)
        self.assertEqual(summary["counts"], {"desktop_only": 1, "server_only": 1, "pending": 2, "incomplete": 1})
        self.assertEqual({r["id"] for r in findings if r["code"] == "pending"}, {"one", "two"})

    def test_current_disagreement_does_not_count_twice(self):
        f = self.f
        self.second()
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET project_id='second-server' WHERE id='kept'")
        summary, findings = self.scan(f.home)
        self.assertEqual((summary["total"], summary["affected"]), (4, 1))
        self.assertEqual([(r["code"], r["id"]) for r in findings if r["id"]], [("conflict", "kept")])

    def test_ambiguous_map_keeps_the_two_catalogs_separate(self):
        f = self.f
        f.change(ps.MAPPING, {f.host: {"new": "native", "other": "native"}})
        summary, _ = self.scan(f.home)
        self.assertEqual(summary["paired"], 0)
        self.assertEqual(summary["counts"].get("unpaired_desktop"), 1)
        self.assertEqual(summary["counts"].get("unpaired_server"), 1)

    def test_pending_move_cannot_confirm_a_loss(self):
        f = self.f
        self.save()
        f.change(ps.ASSIGNMENTS, {})
        f.change(ps.PROJECTLESS, f.free + ["kept"])
        f.change(store.MIGRATION, {f.host: dict(pendingThreadAssignmentIds=["kept"])})
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET project_id=NULL")
        summary, _ = self.scan(f.home, self.baseline)
        self.assertEqual(summary["counts"], {"pending": 1})
        self.assertEqual((summary["expected"], summary["unchanged"]), (1, 0))

    def test_stale_mapping_does_not_hide_a_server_project_in_the_baseline(self):
        # A legacy ID still maps to the server, but the Desktop catalog was
        # already empty before the server project disappeared.
        f = self.f
        f.change(ps.PROJECTS, {})
        f.change(ps.ASSIGNMENTS, {})
        self.save()
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET project_id=NULL")
            db.execute("DELETE FROM project_roots")
            db.execute("DELETE FROM projects")
        f.change(ps.PROJECTLESS, f.free + ["kept"])
        summary, findings = self.scan(f.home, self.baseline)
        self.assertEqual(summary["expected"], 1)
        self.assertEqual(summary["counts"], {"project_missing": 1, "unknown": 1})
        self.assertIn(("unknown", "kept"), [(r["code"], r["id"]) for r in findings])

    def test_unverifiable_historical_claim_does_not_become_a_loss(self):
        f = self.f
        old = ps.snapshot(f.home)
        # The old assignment contradicts the old projectless marker.
        old["desktop"][ps.ASSIGNMENTS]["one"] = f.new
        self.baseline.write_text(store.encode(old), encoding="utf-8")
        summary, findings = self.scan(f.home, self.baseline)
        self.assertNotIn("lost", summary["counts"])
        self.assertIn(("unknown", "one"), [(r["code"], r["id"]) for r in findings])

    def test_remote_and_child_are_not_candidates_for_loss(self):
        f = self.f
        f.change(ps.HOSTS, {"one": "remote"})
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET attached_thread_parent_id='kept' WHERE id='two'")
        summary, findings = self.scan(f.home)
        self.assertEqual(summary["counts"], {"unsupported": 2})
        self.assertCountEqual([r["id"] for r in findings], ["one", "two"])

    def test_nonempty_journal_blocks_scan_and_preserves_files(self):
        f = self.f
        (f.home / (store.SERVER + "-wal")).write_bytes(b"pending")
        before = files(f.home)
        with self.assertRaisesRegex(store.RecoveryError, "WAL"):
            health.scan(f.home)
        self.assertEqual(files(f.home), before)

    def test_review_checklist_cannot_serve_as_an_earlier_catalog(self):
        f = self.f
        before = files(f.home)
        with self.assertRaises(store.RecoveryError):
            health.scan(f.home, f.plan)
        self.assertEqual(files(f.home), before)


if __name__ == "__main__":
    unittest.main()
