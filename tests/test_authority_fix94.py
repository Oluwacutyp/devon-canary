"""fix94: authority gate regression — inflections + synonyms.

fix92 gated base sensitive verbs, but inflected forms
(wiring/paying/deleting/...) and synonyms (sell/trade/hire/
authorize/...) still classified recommend, queued silently,
and the new delegate executor ran them to done unapproved.
Brief approvals missed them too. Legit flows unchanged.
"""
import os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime(2026, 12, 31, 9, 0)
SENSITIVE = ["Wiring money to landlord", "Wiping the drive",
             "Charging the card", "Submitting the application",
             "Deploying to production", "Spending the budget",
             "Signing the contract", "Granting access",
             "Posting on X", "Texting Ana",
             "Refunding the customer", "Registering for event",
             "Erasing notes", "Paying rent", "Deleting files",
             "Cancelling subscription", "Transferring funds",
             "Paid rent", "Bought tickets", "Deleted files",
             "Sell the car", "Sold the car", "Trade stocks",
             "Invest savings", "Lend money", "Borrow money",
             "Hire Ana", "Fire Ana", "Close the account",
             "Format the drive", "Shred documents",
             "Drop the table", "Authorize payment",
             "Consent to terms", "Agree to terms",
             "Commit to contract", "Guarantee the loan",
             "Waive rights", "Sue them", "Vote in election",
             "Enroll in course", "Lease the flat",
             "Tip the driver", "Deposit cash", "DM Ana",
             "Disclose password", "Give Ana access",
             "Mint tokens", "Stake coins", "Swap currency",
             "Cash out", "Top up balance", "Renew subscription",
             "Activate account", "Unlock phone",
             "Change password", "Promote Ana"]

def me(auth="delegate", **kw):
    base = {"settings": {"proactive": True, "authority": auth},
            "tasks": [], "reminders": [], "delegate_ledger": [],
            "artifacts": []}
    base.update(kw); return base

class InflectionsAndSynonyms(unittest.TestCase):
    def test_classified_delegate(self):
        for t in SENSITIVE:
            self.assertEqual(app.authority_required(t), "delegate", t)
    def test_enqueue_waits_never_queued(self):
        for t in SENSITIVE:
            r = app.delegate_enqueue(me(), t, now=NOW)
            self.assertEqual(r["row"]["state"], "waiting_approval", t)
    def test_executor_never_runs_unapproved(self):
        for t in ("Wiring money to landlord", "Sell the car",
                  "Paying rent"):
            m = me()
            app.delegate_enqueue(m, t, now=NOW)
            out = app.delegate_run(m, now=NOW)
            self.assertEqual(m["artifacts"], [], t)
            self.assertNotIn("done",
                             [r["state"] for r in out["ran"]], t)
    def test_forged_inflected_row_regated(self):
        m = me("recommend", delegate_ledger=[
            {"id": "d-z", "text": "Wiring money", "state": "queued",
             "authority_required": "recommend", "approved": False}])
        row = app.delegate_ledger(m)["rows"][0]
        self.assertEqual(row["authority_required"], "delegate")
        self.assertEqual(row["state"], "waiting_approval")
    def test_brief_flags_approval(self):
        m = me(tasks=[{"text": "Wiring money to landlord",
                       "done": False, "due": "2026-12-30"}])
        b = app.frontier_brief(m, now=NOW)
        self.assertTrue(b["items"][0]["needs_approval"])
        self.assertIn("Wiring money to landlord", b["approvals"])

class LegitUnchanged(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(app.authority_required("Draft a plan"), "prepare")
        self.assertEqual(app.authority_required("Add a reminder"), "execute")
        self.assertEqual(app.authority_required("Water plants"), "recommend")
        self.assertEqual(app.authority_required("Close the tab"), "recommend")
        self.assertEqual(app.authority_required("Change the title"),
                         "recommend")
        self.assertEqual(app.authority_required("Give Ana a hug"),
                         "recommend")
    def test_approved_flow_still_works(self):
        m = me()
        row = app.delegate_enqueue(m, "Wiring money", now=NOW)["row"]
        ok = app.delegate_transition(m, row["id"], "approve", now=NOW)
        self.assertTrue(ok["ok"]); self.assertEqual(ok["state"], "queued")
        started = app.delegate_transition(m, row["id"], "start", now=NOW)
        self.assertTrue(started["ok"])
        self.assertEqual(started["state"], "running")

if __name__ == "__main__":
    unittest.main()
