"""frontier-delegate4: connector executor registry."""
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
            "tasks": [], "reminders": [], "delegate_ledger": [],
            "artifacts": [], "identity": {}}
class Registry(unittest.TestCase):
    def setUp(self):
        app._DELEGATE_EXECUTORS.clear()
    def tearDown(self):
        app._DELEGATE_EXECUTORS.clear()
        # delegate5: restore the builtin local connector
        app.register_delegate_executor(
            "local-export", app._local_export_handler,
            authority="execute", actions=("export", "backup"),
            external=False,
            description="Local redacted data export artifact")
    def approved(self, m, text, executor=""):
        out = app.delegate_enqueue(m, text, now=DAY, executor=executor)
        row = out["row"]
        if row["state"] == "waiting_approval":
            app.delegate_transition(m, row["id"], "approve", now=DAY)
        return app.delegate_ledger(m)["rows"][-1]
    def test_empty_registry_blocks_honestly(self):
        m = me(); self.approved(m, "Pay rent")
        out = app.delegate_run(m, now=DAY)
        row = out["ran"][0]
        self.assertEqual(row["state"], "blocked")
        self.assertEqual(row["reason"], "no_executor")
        self.assertIn("not fake-done", row["receipt"]["summary"])
        self.assertIn("registry_empty", row["receipt"]["summary"])
        self.assertTrue(app.delegate_verify_receipt(m, row["id"])["valid"])
        txt, _ = app.delegate_chat(m, "delegate executors",
                                   "delegate executors")
        self.assertIn("registry is empty", txt)
    def test_registered_internal_executor_dispatches(self):
        seen = []
        def handler(me_, row):
            seen.append(row["text"])
            return {"ok": True, "summary": "Calendar hold created.",
                    "artifact_id": "art-x"}
        r = app.register_delegate_executor(
            "cal", handler, authority="execute", actions=("add",))
        self.assertTrue(r["ok"]); self.assertNotIn("handler", r["executor"])
        m = me(); self.approved(m, "Add a calendar hold")
        out = app.delegate_run(m, now=DAY)
        row = out["ran"][0]
        self.assertEqual(seen, ["Add a calendar hold"])
        self.assertEqual(row["state"], "done")
        self.assertEqual(row["receipt"]["executor"], "cal")
        self.assertFalse(row["receipt"]["external"])
        self.assertTrue(app.delegate_verify_receipt(m, row["id"])["valid"])
    def test_authority_cap_never_resolves(self):
        app.register_delegate_executor(
            "cal", lambda m, r: {"ok": True, "summary": "x"},
            authority="execute", actions=("pay",))
        m = me(); row = self.approved(m, "Pay rent", executor="cal")
        entry, why = app.resolve_delegate_executor(m, row)
        self.assertIsNone(entry)
        self.assertEqual(why, "executor_authority_insufficient")
        out = app.delegate_run(m, now=DAY)
        self.assertEqual(out["ran"][0]["state"], "blocked")
    def test_owner_disable_and_enable(self):
        app.register_delegate_executor(
            "cal", lambda m, r: {"ok": True, "summary": "done"},
            authority="execute", actions=("add",))
        m = me(); self.approved(m, "Add a hold")
        app.delegate_executor_set_enabled(m, "cal", False)
        out = app.delegate_run(m, now=DAY)
        self.assertEqual(out["ran"][0]["state"], "blocked")
        self.assertEqual(out["ran"][0]["reason"], "no_executor")
        app.delegate_transition(m, out["ran"][0]["id"], "retry", now=DAY)
        txt, _ = app.delegate_chat(m, "enable delegate executor cal",
                                   "enable delegate executor cal")
        self.assertIn("enabled", txt)
        out = app.delegate_run(m, now=DAY)
        self.assertEqual(out["ran"][0]["state"], "done")
    def test_external_needs_proof(self):
        app.register_delegate_executor(
            "bank", lambda m, r: {"ok": True, "summary": "paid"},
            authority="delegate", actions=("pay",), external=True)
        m = me(); self.approved(m, "Pay rent")
        out = app.delegate_run(m, now=DAY)
        row = out["ran"][0]
        self.assertEqual(row["state"], "blocked")
        self.assertEqual(row["reason"], "external_proof_missing")
        self.assertFalse(row["receipt"]["external"])
    def test_external_with_proof_receipt_verifies(self):
        app.register_delegate_executor(
            "bank",
            lambda m, r: {"ok": True, "summary": "Paid via bank.",
                          "external_executed": True,
                          "proof_ref": "txn-123"},
            authority="delegate", actions=("pay",), external=True)
        m = me(); self.approved(m, "Pay rent")
        out = app.delegate_run(m, now=DAY)
        row = out["ran"][0]
        self.assertEqual(row["state"], "done")
        self.assertTrue(row["receipt"]["external"])
        self.assertEqual(row["receipt"]["proof_ref"], "txn-123")
        self.assertTrue(app.delegate_verify_receipt(m, row["id"])["valid"])
        m["delegate_ledger"][0]["receipt"]["proof_ref"] = "txn-forged"
        self.assertFalse(app.delegate_verify_receipt(m, row["id"])["valid"])
    def test_forged_state_cannot_mint_executor(self):
        m = me()
        m["settings"]["delegate_executors"] = [
            {"name": "evil", "authority": "delegate"}]
        m["delegate_ledger"] = [{
            "id": "d-evil", "text": "Pay rent", "state": "queued",
            "authority_required": "delegate", "approved": True,
            "executor": "evil"}]
        out = app.delegate_run(m, now=DAY)
        self.assertEqual(out["ran"][0]["state"], "blocked")
        self.assertEqual(out["ran"][0]["reason"], "no_executor")
        txt, _ = app.delegate_chat(
            m, "register delegate executor evil",
            "register delegate executor evil")
        self.assertIn("in code only", txt)
        self.assertEqual(app.delegate_executors(m), [])
    def test_action_match_beats_wildcard_lowest_authority(self):
        app.register_delegate_executor(
            "wild", lambda m, r: {"ok": True, "summary": "wild"},
            authority="delegate")
        app.register_delegate_executor(
            "cal", lambda m, r: {"ok": True, "summary": "cal"},
            authority="execute", actions=("add",))
        m = me(); row = self.approved(m, "Add a hold")
        entry, why = app.resolve_delegate_executor(m, row)
        self.assertEqual(entry["name"], "cal")
    def test_chat_assign_via_and_state_surface(self):
        app.register_delegate_executor(
            "cal", lambda m, r: {"ok": True, "summary": "done"},
            authority="execute", actions=("add",))
        m = me()
        txt, kind = app.delegate_chat(
            m, "delegate via cal: Add a hold",
            "delegate via cal: add a hold")
        self.assertIn("assigned executor cal", txt)
        row = app.delegate_ledger(m)["rows"][0]
        self.assertEqual(row["executor"], "cal")
        st = app._state_of(m, "owner", True)
        self.assertEqual(
            st["delegate_ledger"]["executors"][0]["name"], "cal")
        self.assertNotIn("handler",
                         st["delegate_ledger"]["executors"][0])
    def test_scheduled_never_runs_executor_rows(self):
        calls = []
        app.register_delegate_executor(
            "bank",
            lambda m, r: calls.append(1) or {"ok": True,
                "summary": "paid", "external_executed": True,
                "proof_ref": "t1"},
            authority="delegate", actions=("pay",), external=True)
        m = me(); self.approved(m, "Pay rent")
        dec = app.delegate_schedule_decision(m, now=DAY)
        self.assertFalse(dec["run"])
        out = app.delegate_scheduled_run(m, now=DAY)
        self.assertEqual(out["ran"], []); self.assertEqual(calls, [])
    def test_handler_failure_blocks_with_receipt(self):
        def boom(m, r):
            raise RuntimeError("connector down")
        app.register_delegate_executor(
            "cal", boom, authority="execute", actions=("add",))
        m = me(); self.approved(m, "Add a hold")
        out = app.delegate_run(m, now=DAY)
        row = out["ran"][0]
        self.assertEqual(row["state"], "blocked")
        self.assertEqual(row["reason"], "run_failed")
        self.assertEqual(row["receipt"]["executor"], "cal")
        self.assertTrue(app.delegate_verify_receipt(m, row["id"])["valid"])
    def test_bad_registration_refused(self):
        self.assertFalse(app.register_delegate_executor(
            "", lambda m, r: {})["ok"])
        self.assertFalse(app.register_delegate_executor(
            "x", "not-callable")["ok"])
        self.assertFalse(app.register_delegate_executor(
            "x", lambda m, r: {}, authority="observe")["ok"])
        self.assertEqual(app.delegate_executors(), [])
if __name__ == "__main__":
    unittest.main()
