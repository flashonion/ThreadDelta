"""Save, reopen and compare title-free project metadata in an isolated profile."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import project_snapshot as ps
import recovery as core
import recovery_health as health
import recovery_store as store
import test_recovery as fixtures
from test_recovery_members import files


class Baseline(unittest.TestCase):
    def setUp(self):
        self.f = f = fixtures.Batch()
        self.addCleanup(f.doCleanups)
        f.setUp()
        f.change(ps.ASSIGNMENTS, {"kept": f.new})
        self.output = f.base / "项目.json"

    def test_round_trip_and_no_overwrite(self):
        f = self.f
        before = files(f.home)
        with patch.object(store, "connect", side_effect=AssertionError("Unexpected recovery connection")):
            core.save_baseline(f.home, self.output)
            contents = self.output.read_text(encoding="utf-8")
            self.assertNotIn("private title", contents)
            self.assertEqual(json.loads(contents), ps.snapshot(f.home))
            self.assertFalse(core.health(f.home, self.output)["findings"])
            self.assertRaisesRegex(store.RecoveryError, "already exists", health.save, f.home, self.output)
            self.assertEqual(contents, self.output.read_text(encoding="utf-8"))
        self.assertEqual(files(f.home), before)
        self.assertFalse((f.home / store.VAULT).exists())

    def test_closed_inputs_and_separate_output(self):
        f = self.f
        for out in (f.home / "new.json", f.base / "old.sqlite"):
            self.assertRaises(store.RecoveryError, health.save, f.home, out)
            self.assertFalse(out.exists())
        (f.home / (store.SERVER + "-journal")).write_bytes(b"test")
        self.assertRaisesRegex(store.RecoveryError, "journal", health.save, f.home, self.output)
        self.assertFalse(self.output.exists())

    def test_input_changed_at_end_of_read_leaves_no_baseline(self):
        with patch.object(store, "check_windows_handles", side_effect=[None, store.RecoveryError("busy")]):
            self.assertRaisesRegex(store.RecoveryError, "busy", health.save, self.f.home, self.output)
        self.assertFalse(self.output.exists())

    def test_cli_aggregates_require_explicit_details(self):
        f = self.f
        def cli(*flags):
            stream = StringIO()
            with redirect_stdout(stream):
                health.main([str(f.home), *flags])
            return stream.getvalue()
        self.assertNotIn(str(self.output), cli("--save", str(self.output)))
        f.change(ps.ASSIGNMENTS, {})
        f.change(ps.PROJECTLESS, f.free + ["kept"])
        with fixtures.edit(f.s) as db:
            db.execute("UPDATE threads SET project_id=NULL")
        self.assertEqual(json.loads(cli())["counts"], {})
        summary = json.loads(cli("--compare", str(self.output)))
        self.assertEqual(summary["counts"], dict(lost=1))
        self.assertEqual(summary["unchanged"], 0)
        for secret in ("kept", "private title", "Project", str(f.root)):
            self.assertNotIn(secret, str(summary))
        report = json.loads(cli("--compare", str(self.output), "--details"))
        self.assertEqual(report["summary"], summary)
        self.assertEqual(report["findings"][0]["id"], "kept")
        self.assertNotIn("private title", str(report))

    def test_no_overlap_warns_to_check_profile(self):
        from recovery_health_ui import scope
        self.output.write_text(json.dumps({
            ps.PROJECTS: self.f.data[ps.PROJECTS],
            ps.ASSIGNMENTS: {"other-id": self.f.new}
        }), encoding="utf-8")
        summary = health.scan(self.f.home, self.output)["summary"]
        self.assertEqual(summary["overlap"], 0)
        self.assertIn("No chat IDs overlap", scope(summary, lambda zh, en: en))

    def test_prior_dangling_project_does_not_imply_loss(self):
        f = self.f
        self.output.write_text(json.dumps({
            ps.PROJECTS: {}, ps.ASSIGNMENTS: {"one": dict(projectKind="local", projectId="gone")}
        }), encoding="utf-8")
        self.assertEqual(health.scan(f.home, self.output)["summary"]["counts"], dict(unknown=1))


if __name__ == "__main__":
    unittest.main()
