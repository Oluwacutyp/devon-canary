import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
from tests import conftest as sweep

class NeighbourResidualFix6(unittest.TestCase):
    def test_connector_status_not_masked_by_mock_leak(self):
        # DEVON_MOCK=1 leaked from a sibling suite import must not
        # mask fresh-proof status in the connector suite's own setup.
        old_mock, old_gw = app.MOCK, app._gateway
        try:
            app.MOCK = True
            from tests.test_connector_fresh_sendreply import Fresh
            case = Fresh("test_status_not_cached_forever")
            case.setUp()
            try:
                app._gateway = "https://example.invalid"
                self.assertEqual(app.connector_status(),
                                 "gateway-stale-unproven")
            finally:
                case.tearDown()
            self.assertTrue(app.MOCK)  # restored, not clobbered
        finally:
            app.MOCK, app._gateway = old_mock, old_gw
            app._connector_reset()

    def test_sweep_registry_matches_any_invocation_root(self):
        # Strict-xfail registry must apply whether pytest is run from
        # repo root, tests/, or with ./ prefix — otherwise the 12
        # superseded doors32 specs silently un-xfail.
        # fix138: registry shrank fix132; wake id is the sole
        # remaining automation residual (readiness door closed).
        base = ("test_automation_readiness.py::AppSurface::"
                "test_wake_payload_verifies_fake_leg")
        for nodeid in ("tests/" + base, base, "./tests/" + base):
            self.assertTrue(sweep._is_residual(nodeid), nodeid)
        self.assertFalse(sweep._is_residual(
            "tests/test_connector_fresh_sendreply.py::Fresh::"
            "test_status_not_cached_forever"))
        self.assertTrue(sweep._is_doors_skip(
            "test_doors.py::Doors::test_anything"))
        self.assertTrue(sweep._is_doors_skip(
            "tests/test_doors.py::Doors::test_anything"))
        # doors32 spec stays registered strict, not deleted
        ids = sweep.RESIDUALS["test_automation_readiness.py"]
        self.assertEqual(len(ids), 1)  # fix138: fix132 closure
        self.assertIn("superseded", sweep.REASONS[
            "test_automation_readiness.py"])

if __name__ == "__main__":
    unittest.main()
