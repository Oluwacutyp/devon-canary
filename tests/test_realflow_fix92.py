"""fix92: real-flow authority Breaker.

Broken before: (1) sensitive synonyms (wire/publish/submit/deploy/
wipe/charge/...) classified recommend and queued silently within
ceiling; (2) a forged delegate row downgrading authority_required
to a valid lower level kept queued state and start() ran it without
approval; (3) frontier brief needs_approval/approvals missed the
same synonyms. Legit prepare/execute/recommend flows unchanged.
"""
import os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime(2026, 12, 31, 9, 0)
SENSITIVE = ["Wire money to landlord", "Publish the post",
             "Upload the report", "Wipe the drive",
             "Charge the card", "Submit the application",
             "Deploy to production", "Spend the budget",
             "Sign the contract", "Grant access to Ana",
             "Post on X", "Text Ana", "Refund the customer",
             "Register for the event", "Erase all notes"]

def me(auth="delegate", **kw):
    base = {"settings": {"proactive": True, "authority": auth},
            "tasks": [], "reminders": [], "delegate_ledger": []}
    base.update(kw); return base

class SensitiveSynonyms(unittest.TestCase):
    def test_classified_delegate(self):
        for t in SENSITIVE:
            self.assertEqual(app.authority_required(t), "delegate", t)
    def test_enqueue_waits_never_queued(self):
        for t in SENSITIVE:
            r = app.delegate_enqueue(me(), t, now=NOW)
            self.assertEqual(r["row"]["state"], "waiting_approval", t)
    def test_brief_flags_approval(self):
        m = me(tasks=[{"text": "Wire money to landlord",
                       "done": False, "due": "2026-12-30"}])
        b = app.frontier_brief(m, now=NOW)
        self.assertTrue(b["items"][0]["needs_approval"])
        self.assertIn("Wire money to landlord", b["approvals"])
        self.assertTrue(b["interrupt"])

class ForgedDowngrade(unittest.TestCase):
    def test_downgraded_row_regated(self):
        m = me("recommend", delegate_ledger=[
            {"id": "d-x", "text": "Pay rent", "state": "queued",
             "authority_required": "recommend", "approved": False}])
        row = app.delegate_ledger(m)["rows"][0]
        self.assertEqual(row["authority_required"], "delegate")
        self.assertEqual(row["state"], "waiting_approval")
        out = app.delegate_transition(m, "d-x", "start", now=NOW)
        self.assertFalse(out["ok"])
    def test_running_forged_regated(self):
        m = me("delegate", delegate_ledger=[
            {"id": "d-y", "text": "Wire money", "state": "running",
             "authority_required": "observe", "approved": False}])
        row = app.delegate_ledger(m)["rows"][0]
        self.assertEqual(row["state"], "waiting_approval")

class LegitUnchanged(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(app.authority_required("Draft a plan"), "prepare")
        self.assertEqual(app.authority_required("Add a reminder"), "execute")
        self.assertEqual(app.authority_required("Water plants"), "recommend")
        self.assertEqual(app.authority_required("Pay rent"), "delegate")
    def test_approved_flow_still_works(self):
        m = me()
        row = app.delegate_enqueue(m, "Wire money", now=NOW)["row"]
        ok = app.delegate_transition(m, row["id"], "approve", now=NOW)
        self.assertTrue(ok["ok"]); self.assertEqual(ok["state"], "queued")
        started = app.delegate_transition(m, row["id"], "start", now=NOW)
        self.assertTrue(started["ok"]); self.assertEqual(started["state"], "running")

if __name__ == "__main__":
    unittest.main()
