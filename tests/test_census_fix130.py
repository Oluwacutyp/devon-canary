import os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest

# fix130 census delta re-sweep at fix129 head: 565 files batch
# 515 pass / 23 fail / 27 zero (fix126: 561, 433/101/27);
# 11 timing/pollution fails isolated pass -> net 526/12/27.
# Remaining fails: 7 registered superseded + doors lineage +
# 2 pytest-import + 2 cwd-artifact. The 5 files below now pass
# (fix125 packet surfaces, fix129 operator), so their 6 strict
# xfail ids are XPASS-stale and must leave the registry.
REMOVED = {"test_brain_operator.py", "test_entry_readiness.py",
           "test_evidence_bundle.py", "test_operator.py",
           "test_submission_rehearsal.py"}
KEPT = {"test_automation_readiness.py", "test_brain_fallback.py",
        "test_brain_runtime.py", "test_demo_evidence_a11y.py",
        "test_demo_polish.py", "test_rehearsal.py",
        "test_toolbirth.py"}

class Fix130(unittest.TestCase):
    def test_registry_no_xpass_stale_ids(self):
        self.assertTrue(REMOVED.isdisjoint(conftest.RESIDUALS))
        self.assertTrue(REMOVED.isdisjoint(conftest.REASONS))
        self.assertEqual(set(conftest.RESIDUALS), KEPT)
        self.assertEqual(set(conftest.RESIDUALS),
                         set(conftest.REASONS))

    def test_registry_exact_56(self):
        ids = [i for v in conftest.RESIDUALS.values() for i in v]
        self.assertEqual(len(conftest.RESIDUALS), 7)
        self.assertEqual(len(ids), 26)
        self.assertEqual(len(ids), len(set(ids)))
        for fname, fids in conftest.RESIDUALS.items():
            self.assertTrue(all(
                i.startswith("tests/" + fname + "::") for i in fids),
                fname)
            self.assertIn("superseded", conftest.REASONS[fname])

    def test_doors_skip_still_named(self):
        self.assertTrue(conftest._is_doors_skip(
            "test_doors.py::Doors::test_x"))
        self.assertFalse(conftest._is_doors_skip(
            "test_doors60.py::Doors::test_x"))
        for fname in REMOVED:
            self.assertFalse(conftest._is_residual(
                fname + "::X::test_y"), fname)

    def test_valid_tz_none_cached_exact(self):
        import app
        self.assertEqual(app._valid_tz(None), "")
        # outermost cache must serve None: inner layers are
        # ~30 deep and _local_now passes None candidates on
        # every chat/brief (doors remainder, fix130 profile)
        calls = []
        prev = app._valid_tz_prev_f123
        app._valid_tz_prev_f123 = lambda tz: (
            calls.append(tz), prev(tz))[1]
        try:
            app._VALID_TZ_CACHE.pop(None, None)
            self.assertEqual(app._valid_tz(None), "")
            self.assertEqual(app._valid_tz(None), "")
            self.assertEqual(calls, [None])
        finally:
            app._valid_tz_prev_f123 = prev
        self.assertEqual(app._valid_tz(""), "")
        self.assertEqual(app._valid_tz("Africa/Lagos"),
                         "Africa/Lagos")
        self.assertEqual(app._valid_tz("not a tz!!"), "")
        self.assertEqual(app._valid_tz(123), app._valid_tz(123))

if __name__ == "__main__":
    unittest.main()
