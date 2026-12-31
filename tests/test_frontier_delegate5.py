"""frontier-delegate5: first real local connector executor."""
import os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
DAY = datetime(2026, 12, 31, 9, 0)
def me(auth="delegate"):
    return {"settings": {"proactive": True, "authority": auth,
                         "delegate_schedule": {"enabled": True}},
            "tasks": [{"title": "rent"}], "reminders": [],
            "delegate_ledger": [], "artifacts": [],
            "identity": {"name": "A"},
            "connectors": {"k": "v"},
            "nested": {"api_token": "abc123secret",
                       "note": "keep me"}}
class LocalExport(unittest.TestCase):
    def test_registered_at_import_local(self):
        ex = {e["name"]: e for e in app.delegate_executors(me())}
        self.assertIn("local-export", ex)
        self.assertFalse(ex["local-export"]["external"])
        self.assertEqual(ex["local-export"]["authority"], "execute")
        self.assertNotIn("handler", ex["local-export"])
    def test_export_is_execute_level(self):
        self.assertEqual(app.authority_required("Export my data"),
                         "execute")
        self.assertEqual(app.authority_required("Backup my account"),
                         "execute")
        self.assertEqual(app.authority_required("Pay rent"),
                         "delegate")
    def test_end_to_end_artifact_and_receipt(self):
        m = me()
        out = app.delegate_enqueue(m, "Export my data", now=DAY)
        self.assertEqual(out["row"]["state"], "queued")
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertEqual(row["state"], "done")
        self.assertEqual(row["receipt"]["executor"], "local-export")
        self.assertFalse(row["receipt"]["external"])
        self.assertTrue(row["receipt"]["proof_ref"].startswith(
            "artifact:"))
        art = m["artifacts"][-1]
        self.assertEqual(art["kind"], "export")
        self.assertIn("sha256", art["content"])
        self.assertIn("rent", art["content"])
        self.assertTrue(app.delegate_verify_receipt(
            m, row["id"])["valid"])
    def test_secrets_dropped_recursively(self):
        m = me()
        app.delegate_enqueue(m, "Export my data", now=DAY)
        app.delegate_run(m, now=DAY)
        content = m["artifacts"][-1]["content"]
        self.assertNotIn("abc123secret", content)
        self.assertNotIn("connectors", content)
        self.assertIn("keep me", content)
    def test_below_ceiling_waits(self):
        m = me(auth="recommend")
        out = app.delegate_enqueue(m, "Export my data", now=DAY)
        self.assertEqual(out["row"]["state"], "waiting_approval")
        self.assertEqual(m["artifacts"], [])
    def test_owner_disable_gates(self):
        m = me()
        app.delegate_executor_set_enabled(m, "local-export", False)
        app.delegate_enqueue(m, "Export my data", now=DAY)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertEqual(row["state"], "blocked")
        self.assertEqual(m["artifacts"], [])
    def test_unmatched_execute_still_blocks(self):
        m = me()
        out = app.delegate_enqueue(m, "Book a flight", now=DAY)
        if out["row"]["state"] == "waiting_approval":
            app.delegate_transition(m, out["row"]["id"], "approve",
                                    now=DAY)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertEqual(row["state"], "blocked")
        self.assertIn("not fake-done", row["receipt"]["summary"])
    def test_proof_tamper_fails_verify(self):
        m = me()
        app.delegate_enqueue(m, "Export my data", now=DAY)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        m["delegate_ledger"][0]["receipt"]["proof_ref"] = \
            "artifact:forged:sha256:000000000000"
        self.assertFalse(app.delegate_verify_receipt(
            m, row["id"])["valid"])
if __name__ == "__main__":
    unittest.main()
