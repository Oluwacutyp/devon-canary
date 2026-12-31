"""frontier-delegate2: executor + receipts + UI card."""
import os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
NOW = datetime(2026, 12, 31, 9, 0)
def me(auth="prepare"):
    return {"settings": {"proactive": True, "authority": auth},
            "tasks": [], "reminders": [], "delegate_ledger": [],
            "artifacts": []}
class Executor(unittest.TestCase):
    def test_queued_prepare_runs_to_artifact_with_receipt(self):
        m = me(); app.delegate_enqueue(m, "Draft the plan", now=NOW)
        out = app.delegate_run(m, now=NOW)
        r = out["ran"][0]
        self.assertEqual(r["state"], "done"); self.assertEqual(r["attempts"], 1)
        self.assertTrue(r["receipt"]["artifact_id"])
        self.assertEqual(len(m["artifacts"]), 1)
        self.assertTrue(app.delegate_verify_receipt(m, r["id"])["valid"])
    def test_chain_and_tamper_detected(self):
        m = me()
        app.delegate_enqueue(m, "Draft the plan", now=NOW)
        app.delegate_enqueue(m, "Draft the budget outline", now=NOW)
        out = app.delegate_run(m, now=NOW)
        a, b = out["ran"]
        self.assertEqual(b["receipt"]["prev_hash"], a["receipt"]["hash"])
        m["delegate_ledger"][0]["receipt"]["summary"] = "forged"
        self.assertFalse(app.delegate_verify_receipt(m, a["id"])["valid"])
    def test_approved_sensitive_blocks_honestly_never_fake_done(self):
        m = me("delegate")
        row = app.delegate_enqueue(m, "Pay rent", now=NOW)["row"]
        app.delegate_transition(m, row["id"], "approve", now=NOW)
        out = app.delegate_run(m, now=NOW)
        r = out["ran"][0]
        self.assertEqual(r["state"], "blocked"); self.assertEqual(r["reason"], "no_executor")
        self.assertEqual(r["receipt"]["outcome"], "blocked")
        self.assertEqual(m["artifacts"], [])
    def test_ceiling_drop_regates_at_run(self):
        m = me("prepare")
        app.delegate_enqueue(m, "Draft the plan", now=NOW)
        m["settings"]["authority"] = "observe"
        r = app.delegate_run(m, now=NOW)["ran"][0]
        self.assertEqual(r["state"], "waiting_approval")
        self.assertEqual(m["artifacts"], [])
    def test_runner_failure_blocks_with_receipt(self):
        m = me(); app.delegate_enqueue(m, "Draft the plan", now=NOW)
        def boom(me_, row): raise RuntimeError("disk gone")
        r = app.delegate_run(m, runner=boom, now=NOW)["ran"][0]
        self.assertEqual(r["state"], "blocked")
        self.assertEqual(r["receipt"]["outcome"], "failed")
        self.assertIn("disk gone", r["receipt"]["summary"])
    def test_forged_receipt_sanitised(self):
        m = me(); app.delegate_enqueue(m, "Draft the plan", now=NOW)
        app.delegate_run(m, now=NOW)
        m["delegate_ledger"][0]["receipt"] = {"outcome": "done", "hash": "zz"}
        m["delegate_ledger"][0]["attempts"] = True
        row = app.delegate_ledger(m)["rows"][0]
        self.assertNotIn("receipt", row); self.assertEqual(row["attempts"], 0)
    def test_chat_run_and_status_receipt(self):
        m = me()
        app.delegate_chat(m, "delegate: Draft the plan", "delegate: draft the plan")
        reply, tool = app.delegate_chat(m, "run delegate queue", "run delegate queue")
        self.assertEqual(tool, "delegate.run"); self.assertIn("receipt", reply)
        status, _ = app.delegate_chat(m, "delegate status", "delegate status")
        self.assertIn("Last receipt", status)
    def test_ui_card_in_bundle(self):
        page = app._html()
        self.assertIn('id="delegatecard"', page)
        self.assertIn("renderDelegate", page)
        self.assertIn("Delegate queue", page)
if __name__ == "__main__":
    unittest.main()
