"""frontier-delegate3: receipt in brief + scheduled quiet runs."""
import os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
DAY = datetime(2026, 12, 31, 9, 0)
NIGHT = datetime(2026, 12, 31, 23, 30)
def me(auth="prepare", proactive=True, schedule=True):
    return {"settings": {"proactive": proactive, "authority": auth,
                         "delegate_schedule": {"enabled": schedule}},
            "tasks": [], "reminders": [], "delegate_ledger": [],
            "artifacts": [], "identity": {}}
class BriefReceipts(unittest.TestCase):
    def test_verified_receipt_in_brief_and_reply(self):
        m = me(); app.delegate_enqueue(m, "Draft the plan", now=DAY)
        app.delegate_run(m, now=DAY)
        b = app.frontier_brief(m, now=DAY)
        self.assertEqual(len(b["delegate_receipts"]), 1)
        r = b["delegate_receipts"][0]
        self.assertTrue(r["verified"]); self.assertEqual(r["outcome"], "done")
        self.assertTrue(r["artifact_id"])
        reply = app._brief_reply(m)
        self.assertIn("Delegate receipt", reply)
        self.assertIn("verified", reply)
        self.assertLess(reply.index("Delegate receipt"),
                        reply.index("Next:"))
    def test_tampered_receipt_excluded_and_counted(self):
        m = me(); app.delegate_enqueue(m, "Draft the plan", now=DAY)
        app.delegate_run(m, now=DAY)
        m["delegate_ledger"][0]["receipt"]["summary"] = "forged done"
        b = app.frontier_brief(m, now=DAY)
        self.assertEqual(b["delegate_receipts"], [])
        self.assertEqual(b["delegate_receipts_invalid"], 1)
        reply = app._brief_reply(m)
        self.assertNotIn("forged done", reply)
        self.assertIn("failed verification", reply)
    def test_no_receipt_no_line(self):
        m = me()
        self.assertEqual(app.frontier_brief(m, now=DAY)
                         ["delegate_receipts"], [])
        self.assertNotIn("Delegate receipt", app._brief_reply(m))
class ScheduledQuiet(unittest.TestCase):
    def test_quiet_hours_refuse_and_burn_nothing(self):
        m = me(); app.delegate_enqueue(m, "Draft the plan", now=DAY)
        dec = app.delegate_schedule_decision(m, now=NIGHT)
        self.assertFalse(dec["run"]); self.assertEqual(dec["reason"], "quiet_hours")
        out = app.delegate_scheduled_run(m, now=NIGHT)
        self.assertEqual(out["ran"], [])
        row = app.delegate_ledger(m)["rows"][0]
        self.assertEqual(row["state"], "queued")
        self.assertNotIn("receipt", row); self.assertEqual(m["artifacts"], [])
    def test_schedule_and_proactive_off_refuse(self):
        m = me(schedule=False)
        app.delegate_enqueue(m, "Draft the plan", now=DAY)
        self.assertEqual(app.delegate_schedule_decision(m, now=DAY)
                         ["reason"], "schedule_off")
        m2 = me(proactive=False)
        app.delegate_enqueue(m2, "Draft the plan", now=DAY)
        self.assertEqual(app.delegate_schedule_decision(m2, now=DAY)
                         ["reason"], "proactive_off")
    def test_quiet_boundaries(self):
        m = me(); app.delegate_enqueue(m, "Draft the plan", now=DAY)
        for h, want in ((6, "quiet_hours"), (7, "scheduled"),
                        (21, "scheduled"), (22, "quiet_hours")):
            dec = app.delegate_schedule_decision(
                m, now=datetime(2026, 12, 31, h, 0))
            self.assertEqual(dec["reason"], want, h)
    def test_sensitive_and_execute_never_scheduled(self):
        m = me("delegate")
        app.delegate_enqueue(m, "Pay rent", now=DAY)
        row = app.delegate_ledger(m)["rows"][0]
        app.delegate_transition(m, row["id"], "approve", now=DAY)
        app.delegate_enqueue(m, "Add a calendar hold", now=DAY)
        dec = app.delegate_schedule_decision(m, now=DAY)
        self.assertFalse(dec["run"])
        self.assertEqual(dec["reason"], "no_eligible_queued")
        out = app.delegate_scheduled_run(m, now=DAY)
        self.assertEqual(out["ran"], []); self.assertEqual(m["artifacts"], [])
    def test_scheduled_run_eligible_only_order_restored(self):
        m = me("delegate")
        app.delegate_enqueue(m, "Pay rent", now=DAY)
        pay = app.delegate_ledger(m)["rows"][0]
        app.delegate_transition(m, pay["id"], "approve", now=DAY)
        app.delegate_enqueue(m, "Draft the plan", now=DAY)
        before = [r["id"] for r in app.delegate_ledger(m)["rows"]]
        out = app.delegate_scheduled_run(m, now=DAY)
        self.assertEqual(len(out["ran"]), 1)
        self.assertEqual(out["ran"][0]["text"], "Draft the plan")
        self.assertEqual(out["ran"][0]["state"], "done")
        self.assertTrue(app.delegate_verify_receipt(
            m, out["ran"][0]["id"])["valid"])
        rows = app.delegate_ledger(m)["rows"]
        self.assertEqual([r["id"] for r in rows], before)
        self.assertEqual(rows[0]["state"], "queued")  # pay untouched
        self.assertNotIn("receipt", rows[0])
        sched = m["settings"]["delegate_schedule"]
        self.assertEqual(sched["last_ran"], [out["ran"][0]["id"]])
        self.assertTrue(sched["last_run"])
        # receipt now surfaces in brief
        b = app.frontier_brief(m, now=DAY)
        self.assertEqual(len(b["delegate_receipts"]), 1)
    def test_chat_toggle_and_status(self):
        m = me(schedule=False)
        reply, tool = app.delegate_chat(
            m, "schedule delegate runs on", "schedule delegate runs on")
        self.assertEqual(tool, "delegate.schedule")
        self.assertTrue(m["settings"]["delegate_schedule"]["enabled"])
        reply, _ = app.delegate_chat(
            m, "delegate schedule status", "delegate schedule status")
        self.assertIn("on", reply); self.assertIn("quiet", reply.lower())
        app.delegate_chat(m, "schedule delegate runs off",
                          "schedule delegate runs off")
        self.assertFalse(m["settings"]["delegate_schedule"]["enabled"])
if __name__ == "__main__":
    unittest.main()
