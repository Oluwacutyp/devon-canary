"""frontier-delegate1: delegate ledger consuming authority ladder.
Broken before: ceiling/approval flags existed with no record of
delegated work, no states/transitions, owner could not ask what
is queued/running/waiting."""
import os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime(2026, 12, 31, 9, 0)
def me(**kw):
    base = {"settings": {"proactive": True, "authority": "recommend"},
            "tasks": [], "reminders": [], "delegate_ledger": []}
    base.update(kw); return base

class EnqueueGating(unittest.TestCase):
    def test_sensitive_waits_never_queued(self):
        m = me(settings={"authority": "delegate"})
        r = app.delegate_enqueue(m, "Pay rent", now=NOW)
        self.assertTrue(r["created"])
        self.assertEqual(r["row"]["state"], "waiting_approval")
        self.assertEqual(r["row"]["reason"], "explicit_approval")
        self.assertEqual(r["row"]["authority_required"], "delegate")
    def test_above_ceiling_waits_within_ceiling_queues(self):
        m = me()  # recommend ceiling
        r = app.delegate_enqueue(m, "Draft the plan", now=NOW)
        self.assertEqual(r["row"]["state"], "waiting_approval")
        self.assertEqual(r["row"]["reason"], "above_authority_ceiling")
        m2 = me(settings={"authority": "prepare"})
        r2 = app.delegate_enqueue(m2, "Draft the plan", now=NOW)
        self.assertEqual(r2["row"]["state"], "queued")
    def test_duplicate_active_not_stacked(self):
        m = me(settings={"authority": "execute"})
        a = app.delegate_enqueue(m, "Add a reminder", now=NOW)
        b = app.delegate_enqueue(m, "add a reminder", now=NOW)
        self.assertTrue(a["created"]); self.assertFalse(b["created"])
        self.assertEqual(a["row"]["id"], b["row"]["id"])
        self.assertEqual(len(m["delegate_ledger"]), 1)

class Transitions(unittest.TestCase):
    def test_approve_queues_not_executes_then_start_complete(self):
        m = me(settings={"authority": "delegate"})
        row = app.delegate_enqueue(m, "Send the email", now=NOW)["row"]
        bad = app.delegate_transition(m, row["id"], "start", now=NOW)
        self.assertFalse(bad["ok"])  # waiting cannot start
        ok = app.delegate_transition(m, row["id"], "approve", now=NOW)
        self.assertTrue(ok["ok"]); self.assertEqual(ok["state"], "queued")
        self.assertTrue(ok["row"]["approved"])
        self.assertEqual(app.delegate_transition(
            m, row["id"], "start", now=NOW)["state"], "running")
        self.assertEqual(app.delegate_transition(
            m, row["id"], "complete", now=NOW)["state"], "done")
        # done is terminal
        self.assertFalse(app.delegate_transition(
            m, row["id"], "cancel", now=NOW)["ok"])
    def test_start_regates_when_ceiling_dropped(self):
        m = me(settings={"authority": "execute"})
        row = app.delegate_enqueue(m, "Add a reminder", now=NOW)["row"]
        self.assertEqual(row["state"], "queued")
        m["settings"]["authority"] = "observe"
        out = app.delegate_transition(m, row["id"], "start", now=NOW)
        self.assertFalse(out["ok"])
        self.assertEqual(out["state"], "waiting_approval")
    def test_reject_and_unknown_ref_change_nothing(self):
        m = me()
        row = app.delegate_enqueue(m, "Pay rent", now=NOW)["row"]
        self.assertFalse(app.delegate_transition(m, "nope", "approve")["ok"])
        out = app.delegate_transition(m, row["id"], "reject", now=NOW)
        self.assertEqual(out["state"], "cancelled")

class BriefAndChat(unittest.TestCase):
    def test_brief_and_proactive_consume_waiting(self):
        m = me(tasks=[])
        app.delegate_enqueue(m, "Pay rent", now=NOW)
        b = app.frontier_brief(m, now=NOW)
        self.assertEqual(b["delegate"]["counts"]["waiting_approval"], 1)
        self.assertIn("Pay rent", b["approvals"])
        self.assertTrue(b["interrupt"])
        d = app.proactive_decision(m, now=NOW)
        self.assertTrue(d["send"]); self.assertIn("Pay rent", d["body"])
        self.assertIn("Delegate ledger", app._brief_reply(m))
    def test_chat_commands_end_to_end(self):
        m = me()
        reply, tool = app.delegate_chat(m, "delegate: Pay rent",
                                        "delegate: pay rent")
        self.assertEqual(tool, "delegate.add")
        self.assertIn("waiting on your approval", reply)
        rid = m["delegate_ledger"][0]["id"]
        reply, _ = app.delegate_chat(m, f"approve delegate {rid}",
                                     f"approve delegate {rid}")
        self.assertIn("not executed yet", reply)
        reply, tool = app.delegate_chat(m, "delegate status",
                                        "delegate status")
        self.assertIn("1 queued", reply)
        self.assertIsNone(app.delegate_chat(m, "hello there", "hello there"))
    def test_delegate_approvals_sync_dedupes(self):
        m = me(tasks=[{"text": "Pay rent", "done": False,
                       "due": "2026-12-30"}])
        first = app.delegate_from_brief(m, now=NOW)
        second = app.delegate_from_brief(m, now=NOW)
        self.assertEqual(len(first["added"]), 1)
        self.assertEqual(len(second["added"]), 0)
    def test_forged_rows_sanitised_and_blank_key(self):
        self.assertIn("delegate_ledger", app._blank())
        m = me(delegate_ledger=[{"text": "Pay rent", "state": "god",
                                 "authority_required": "god"},
                                {"text": "token: abcdefghijklmnop",
                                 "state": "queued"}, "junk", 42])
        led = app.delegate_ledger(m)
        self.assertEqual(led["rows"][0]["state"], "blocked")
        self.assertEqual(led["rows"][0]["authority_required"], "delegate")
        self.assertEqual(led["rows"][1]["text"], "[redacted]")
        self.assertEqual(len(led["rows"]), 2)
    def test_chat_persists_across_turns(self):
        r = app.chat("delegate: Pay rent", session="")
        sess = (r.get("state") or {}).get("session", "")
        self.assertTrue(sess)
        r2 = app.chat("delegate status", session=sess)
        self.assertIn("1 waiting on you", r2["reply"])
        self.assertEqual(
            r2["state"]["delegate_ledger"]["counts"]["waiting_approval"], 1)
    def test_chat_route_wired(self):
        src = open(os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "app.py")).read()
        self.assertIn("delegate_chat(me, msg, low)", src)
        self.assertIn('"delegate_ledger":[]', src)

if __name__ == "__main__":
    unittest.main()
