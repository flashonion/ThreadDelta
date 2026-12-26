"""Guard the transition from an in-memory GUI selection to a verified batch."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import project_snapshot as ps
import recovery
import recovery_review
from recovery_demo import sample_profile
import test_recovery_gui as fixtures


class Standalone(unittest.TestCase):
    def test_direct_review_and_undo(self):
        with sample_profile() as (home, _, old, chosen, controls):
            before = ps.snapshot(home)
            choice, = recovery.scan(home, old)
            self.assertRaises(recovery.RecoveryError, recovery.latest_batch, home)
            self.assertEqual([e["evidence"] for e in choice["entries"]], ["prior"] * 21 + ["hint"] * 18)
            self.assertEqual({e["id"] for e in choice["entries"]}, set(chosen))
            plan = recovery_review.make_plan(choice, chosen)
            p, = recovery.preview(home, plan)
            self.assertEqual(p["pending"], 39)
            result = recovery.apply(home, plan, p["target"], p["token"])
            self.assertEqual(recovery.latest_batch(home), Path(result["folder"]))
            self.assertEqual(recovery.verify(home, result["folder"])["verified"], 39)
            self.assertEqual(ps.snapshot(home)["desktop"][ps.PROJECTLESS], controls)
            self.assertEqual(recovery.scan(home, old)[0]["entries"], [])
            recovery.undo(home, result["folder"])
            self.assertEqual(ps.snapshot(home), before)

    def test_memory_plan_revalidated_at_apply(self):
        with sample_profile() as (home, _, old, chosen, controls):
            choice, = recovery.scan(home, old)
            plan = recovery_review.make_plan(choice, chosen)
            p, = recovery.preview(home, plan)
            plan["entries"][0]["id"] = controls[0]
            self.assertRaises(recovery.RecoveryError, recovery.apply, home, plan, p["target"], p["token"])
            self.assertFalse((home / ".threaddelta-recovery").exists())
            plan["demo"] = True
            self.assertRaises(recovery.RecoveryError, recovery.preview, home, plan)

    def test_disposable_approval_and_interrupted_history(self):
        with sample_profile() as (home, _, old, chosen, controls):
            target, = recovery.scan(home, old)
            for i in range(2):
                plan = recovery_review.make_plan(target, chosen[i:i+1])
                p, = recovery.preview(home, plan)
                if i:
                    latest = recovery.apply(home, plan, p["target"], p["token"])
                else:
                    with patch.object(recovery.store, "update_desktop", side_effect=OSError()):
                        with self.assertRaises(recovery.RecoveryError) as exc:
                            recovery.apply(home, plan, p["target"], p["token"])
                        interrupted = Path(exc.exception.folder)
            self.assertEqual(recovery.latest_batch(home), interrupted)
            recovery.resume(home, interrupted, "prepared")
            self.assertEqual(recovery.latest_batch(home), Path(latest["folder"]))


class SelectTarget(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.GuiTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.app = self.f.app
        self.plan = dict(entries=[dict(id="demo-1", evidence="prior")])

    def choose(self, manual=False):
        f, a = self.f, self.app
        fixtures.ui.filedialog.askopenfilename.return_value = "old.json.bak"
        with patch.object(fixtures.ui, "Picker") as picker:
            picker.return_value.show.return_value = (self.plan, "first", "app-first")
            a.find_chats(manual)
            a.pool.submit.assert_called_with(f.backend.scan, Path("test-home"),
                                             None if manual else Path("old.json.bak"), False)
            _, call, op, job = f.root.after.call_args.args
            self.assertEqual(op, "scan")
            job.set_result([fixtures.preview("first"), fixtures.preview("other")])
            call(op, job)
            a.pool.submit.assert_called_with(f.backend.preview, Path("test-home"), self.plan)

    def test_keep_destination_from_review(self):
        self.choose()
        f, a = self.f, self.app
        f.finish([fixtures.preview("other"), fixtures.preview("first")])
        self.assertEqual(len(a.choices), 1)
        self.assertEqual(a.choice["target"], "first")
        self.assertFalse(f.enabled(a.primary))
        f.consent()
        a.run("apply")
        a.pool.submit.assert_called_with(f.backend.apply, Path("test-home"), self.plan, "first", "snapshot-first")
        f.finish(fixtures.result("restored"))
        self.assertIsNone(a.selection)

    def test_never_fall_back_to_different_destination(self):
        self.choose(True)
        f, a = self.f, self.app
        f.finish([fixtures.preview("other"), dict(fixtures.preview("first"), server="new-id")])
        self.assertIsNone(a.choice)
        self.assertFalse(f.enabled(a.primary))
        f.folder("home", "another")
        self.assertIsNone(a.selection)

    def test_cancel_clears_earlier_preview(self):
        f, a = self.f, self.app
        f.load(fixtures.preview())
        f.consent()
        with patch.object(fixtures.ui, "Picker") as picker:
            picker.return_value.show.return_value = None
            a.find_chats(True)
            f.finish([fixtures.preview()])
        self.assertFalse(f.enabled(a.primary))
        self.assertIsNone(a.choice)
        self.assertIsNone(a.paths["checklist"])
        self.assertIsNone(a.selection)


if __name__ == "__main__":
    unittest.main()
