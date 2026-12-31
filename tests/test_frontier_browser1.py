"""frontier-browser1: browser delegation, no external claim."""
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
            "artifacts": [], "identity": {"name": "A"},
            "facts": []}
class BrowserDelegate(unittest.TestCase):
    def tearDown(self):
        app.register_browser_delegate_runner(
            app._browser_delegate_real_runner)
    def test_plan_steps_and_authority(self):
        p = app.browser_delegate_plan(
            "open https://example.com then click \"Prices\"")
        self.assertEqual([s["action"] for s in p["steps"]],
                         ["navigate", "click", "extract"])
        self.assertEqual(p["authority_required"], "execute")
        self.assertFalse(p["checkpoint"])
        self.assertTrue(p["complete"])
    def test_checkpoint_forces_waiting_even_at_delegate_ceiling(self):
        m = me("delegate")
        out = app.browser_delegate_enqueue(
            m, "open https://shop.example.com and click "
               "\"Pay now\"", now=DAY)
        row = out["row"]
        self.assertTrue(out["plan"]["checkpoint"])
        self.assertEqual(row["authority_required"], "delegate")
        self.assertEqual(row["state"], "waiting_approval")
        self.assertEqual(row["executor"], "browser-delegate")
        # Approving queues only; it clicks nothing.
        app.delegate_transition(m, row["id"], "approve", now=DAY)
        self.assertEqual(app.delegate_ledger(m)["rows"][0]["state"],
                         "queued")
    def test_no_runner_blocks_honestly_no_external_claim(self):
        app.register_browser_delegate_runner(None)
        m = me("execute")
        out = app.browser_delegate_enqueue(
            m, "search for trains on example.com", now=DAY)
        self.assertEqual(out["row"]["state"], "queued")
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertEqual(row["state"], "blocked")
        self.assertEqual(row["reason"], "external_proof_missing")
        self.assertFalse(row["receipt"]["external"])
        self.assertEqual(row["receipt"]["executor"],
                         "browser-delegate")
        self.assertIn("not marked done",
                      row["receipt"]["summary"])
        self.assertTrue(app.delegate_verify_receipt(
            m, row["id"])["valid"])
        self.assertEqual(m["artifacts"][-1]["kind"],
                         "browser-delegate-plan")
    def test_runner_proof_and_checkpoint_completion(self):
        m = me("delegate")
        out = app.browser_delegate_enqueue(
            m, "open https://shop.example.com and submit the form",
            now=DAY)
        app.delegate_transition(m, out["row"]["id"], "approve",
                                now=DAY)
        seen = {}
        def runner(me_, row, plan):
            seen["plan"] = plan
            return {"ok": True, "external_executed": True,
                    "proof_ref": "browser:session-1:shot-2",
                    "completed_steps": list(range(len(plan))),
                    "summary": "Submitted; confirmation shown."}
        app.register_browser_delegate_runner(runner)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertEqual(row["state"], "done")
        self.assertTrue(row["receipt"]["external"])
        self.assertEqual(row["receipt"]["proof_ref"],
                         "browser:session-1:shot-2")
        self.assertTrue(app.delegate_verify_receipt(
            m, row["id"])["valid"])
        self.assertTrue(any(s["checkpoint"]
                            for s in seen["plan"]))
    def test_runner_skipping_checkpoint_not_done(self):
        m = me("delegate")
        out = app.browser_delegate_enqueue(
            m, "open https://shop.example.com and submit the form",
            now=DAY)
        app.delegate_transition(m, out["row"]["id"], "approve",
                                now=DAY)
        app.register_browser_delegate_runner(
            lambda me_, row, plan: {
                "ok": True, "external_executed": True,
                "proof_ref": "browser:x",
                "completed_steps": [0], "summary": "did some"})
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertNotEqual(row["state"], "done")
        self.assertIn("browser_checkpoint_not_completed",
                      row["receipt"]["summary"])
    def test_forged_plan_cannot_downgrade_checkpoint(self):
        m = me("execute")
        m["delegate_ledger"] = [{
            "id": "d-forged1", "text": "browser job",
            "state": "queued", "authority_required": "recommend",
            "approved": False, "executor": "browser-delegate",
            "browser_checkpoint": False,
            "browser_plan": [{"action": "click",
                              "label": "Pay now",
                              "url": "https://shop.example.com",
                              "authority": "observe",
                              "checkpoint": False}]}]
        row = app.delegate_ledger(m)["rows"][0]
        self.assertTrue(row["browser_checkpoint"])
        self.assertEqual(row["authority_required"], "delegate")
        ran = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertEqual(ran["state"], "waiting_approval")
    def test_bad_urls_and_incomplete_plan(self):
        for bad in ("open https://user:pass@example.com",
                    "open http://127.0.0.1/admin",
                    "open https://example.com:8443/x"):
            p = app.browser_delegate_plan(bad)
            self.assertEqual(p["url"], "", bad)
        m = me("execute")
        out = app.browser_delegate_enqueue(
            m, "browse somewhere nice", now=DAY)
        self.assertFalse(out["plan"]["complete"])
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertNotEqual(row["state"], "done")
        self.assertIn("browser_plan_incomplete",
                      row["receipt"]["summary"])
    def test_chat_and_authority_shape(self):
        self.assertEqual(app.authority_required(
            "search for flights on example.com"), "execute")
        self.assertEqual(app.authority_required(
            "open https://example.com and pay"), "delegate")
        m = me("recommend")
        txt, tool = app.delegate_chat(
            m, "delegate browser: open https://example.com",
            "delegate browser: open https://example.com")
        self.assertEqual(tool, "delegate.browser")
        self.assertIn("waiting_approval", txt)
        txt, _ = app.delegate_chat(m, "browser delegate status",
                                   "browser delegate status")
        self.assertIn("runner registered in code", txt)
        b = app.frontier_brief(m, now=DAY)
        self.assertIn("browser_delegate", b)
        self.assertTrue(b["browser_delegate"]["runner_registered"])
if __name__ == "__main__":
    unittest.main()
