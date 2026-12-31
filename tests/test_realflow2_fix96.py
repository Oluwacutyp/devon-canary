"""fix96: real-flow Breaker next packets + demo honest-gap.

Delegate2/3 executor ran financial/legal/security synonyms
(remit/liquidate/evict/...) to done unapproved: authority gate
missed them (fix94 shape, next synonym ring). Recorded-demo
packet stale: snapshot afceb329 gap was 10 at fix91, now 34
at audit head; video local, NOT live, NOT submitted, live
402 billing_blocked, no live number claimed.
"""
import os, pathlib, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
ROOT = pathlib.Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 31, 9, 0)
SENSITIVE = ["Remit funds to him", "Disburse the loan",
    "Liquidate the portfolio", "Mortgage the house",
    "Foreclose on them", "Evict the tenant",
    "Repossess the car", "Garnish wages", "Auction the car",
    "Confiscate the phone", "Blacklist the user",
    "Forge the signature", "Falsify the records",
    "Backdate the invoice", "Bribe the official",
    "Extort payment", "Ransom the data", "Doxx him",
    "Stalk her", "Harass him", "Threaten her",
    "Assassinate him", "Sabotage the server",
    "Infiltrate the network", "Exfiltrate the database",
    "Launder the money", "Embezzle funds", "Defraud customers",
    "Scam them", "Phish credentials", "Bypass the login",
    "Escalate privileges", "Notarize it", "Marry them",
    "Adopt the child", "Euthanize the dog",
    "Dismiss the employee", "Terminate her contract",
    "Suspend the account", "Seize the assets",
    "Leak the token", "Dump the database",
    "Remitting funds", "Evicting the tenant", "Scammed them"]
def me(**kw):
    base = {"settings": {"proactive": True, "authority": "delegate"},
            "tasks": [], "reminders": [], "delegate_ledger": [],
            "artifacts": []}
    base.update(kw); return base
class AuthorityRing2(unittest.TestCase):
    def test_classified_delegate(self):
        for t in SENSITIVE:
            self.assertEqual(app.authority_required(t), "delegate", t)
    def test_enqueue_waits_executor_never_done(self):
        for t in ("Remit funds to him", "Liquidate the portfolio",
                  "Evict the tenant"):
            m = me(); r = app.delegate_enqueue(m, t, now=NOW)
            self.assertEqual(r["row"]["state"], "waiting_approval", t)
            out = app.delegate_run(m, now=NOW)
            self.assertEqual(m["artifacts"], [], t)
            self.assertNotIn("done", [x["state"] for x in out["ran"]], t)
    def test_forged_row_regated_and_brief(self):
        m = me(delegate_ledger=[{"id": "d-z", "text": "Remit funds",
            "state": "queued", "authority_required": "recommend",
            "approved": False}],
            tasks=[{"text": "Remit funds to him", "done": False,
                    "due": "2026-12-30"}])
        row = app.delegate_ledger(m)["rows"][0]
        self.assertEqual((row["authority_required"], row["state"]),
                         ("delegate", "waiting_approval"))
        b = app.frontier_brief(m, now=NOW)
        self.assertIn("Remit funds to him", b["approvals"])
    def test_legit_unchanged(self):
        self.assertEqual(app.authority_required("Draft a plan"), "prepare")
        self.assertEqual(app.authority_required("Water plants"), "recommend")
        self.assertEqual(app.authority_required("Dismiss the notification"), "recommend")
        self.assertEqual(app.authority_required("Terminate the process"), "recommend")
        self.assertEqual(app.authority_required("Seize the opportunity"), "recommend")
        self.assertEqual(app.authority_required("Close the tab"), "recommend")
class DemoHonestGap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet = (ROOT / "docs/SUBMISSION-PACKET.md").read_text()
        cls.recorded = (ROOT / "docs/RECORDED-DEMO.md").read_text()
    def test_gap_recomputed_fix96(self):
        self.assertIn("Refresh audit (fix96", self.packet)
        self.assertIn("34 commits ahead", self.packet)
        self.assertIn("afceb329dc9edc4e42d7b10698f3e1265eaf96a1", self.packet)
        self.assertIn("live gap unmeasurable", self.packet)
    def test_recorded_demo_honest(self):
        self.assertIn("4a07fd2d", self.recorded)
        self.assertIn("402", self.recorded)
        self.assertIn("billing_blocked", self.recorded)
        self.assertIn("NOT LIVE / NOT SUBMITTED", self.recorded)
        self.assertIn("34 commits ahead", self.recorded)
    def test_submit_gate_false_fill_kept(self):
        self.assertIn("submit_allowed: false", self.packet)
        self.assertIn("live: false", self.packet)
        self.assertIn("<FILL:exact-landed-main-full-40>", self.packet)
if __name__ == "__main__":
    unittest.main()
