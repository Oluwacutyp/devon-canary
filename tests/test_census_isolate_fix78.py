import os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest

class CensusIsolateFix78(unittest.TestCase):
    def test_registry_exact_after_isolate(self):
        # Isolate rerun at fix77 bd0ad4bc (+recarried head): every
        # census FAIL cluster failure is exactly a registered
        # strict-xfail id, except rehearsal local-pass which now
        # PASSES isolated (twice) -> strict XPASS, registry stale.
        self.assertEqual(len(conftest.RESIDUALS), 12)
        self.assertEqual(
            sum(len(v) for v in conftest.RESIDUALS.values()), 62)
        all_ids = [i for v in conftest.RESIDUALS.values() for i in v]
        self.assertNotIn(
            "tests/test_rehearsal.py::Recorder::"
            "test_local_pass_receipt_no_session", all_ids)
        self.assertEqual(len(all_ids), len(set(all_ids)))

    def test_doors466_skip_named(self):
        self.assertTrue(conftest._is_doors_skip(
            "test_doors.py::Doors::test_x"))
        self.assertFalse(conftest._is_doors_skip(
            "test_doors34.py::Doors::test_x"))

    def test_web18_send_stale_pin_current_spelling(self):
        # Send stale-gen path respelled wait.fail -> _fail
        # (behaviour preserved: _genStale set + Account changed
        # failure surfaced); pin must name current spelling.
        app_src = open(os.path.join(ROOT, "app.py")).read()
        self.assertIn('_fail("Account changed', app_src)
        self.assertIn("d._genStale=true", app_src)
        web18 = open(os.path.join(
            ROOT, "tests", "test_web_constitution18.py")).read()
        self.assertIn('_fail("Account changed', web18)
        self.assertNotIn('wait.fail("Account changed', web18)

if __name__ == "__main__":
    unittest.main()
