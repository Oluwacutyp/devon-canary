"""frontier-authority2: approval checkpoints UX."""
import os, sys, tempfile, unittest
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
DAY = datetime(2026, 12, 31, 9, 0)
def me(auth="delegate"):
    return {"settings": {"proactive": True, "authority": auth},
            "tasks": [], "reminders": [], "delegate_ledger": [],
            "artifacts": [], "identity": {"name": "A"},
            "facts": []}
class Checkpoints(unittest.TestCase):
    def test_descriptor_explains_why_and_what(self):
        m = me()
        r = app.delegate_enqueue(m, "pay the rent", now=DAY)
        cps = app.authority_checkpoints(m, now=DAY)
        self.assertEqual(cps["waiting"], 1)
        n = cps["next"]
        self.assertEqual(n["id"], r["row"]["id"])
        self.assertIn("explicit approval", n["why"])
        self.assertIn("Queues only", n["what_if_approve"])
        self.assertIn("Cancels", n["what_if_reject"])
        self.assertEqual(n["options"], ["approve", "reject"])
        self.assertTrue(n["reversible"])
        self.assertFalse(n["live"])
    def test_above_ceiling_why_and_stale(self):
        m = me(auth="recommend")
        app.delegate_enqueue(m, "draft the plan",
                             now=DAY - timedelta(days=3))
        n = app.authority_checkpoints(m, now=DAY)["next"]
        self.assertIn("above your recommend ceiling", n["why"])
        self.assertTrue(n["stale"])
        self.assertGreater(n["age_hours"], 48)
    def test_approve_stamps_expiry_and_undo(self):
        m = me()
        rid = app.delegate_enqueue(m, "send the email",
                                   now=DAY)["row"]["id"]
        out = app.authority_decide(m, rid, "approve", now=DAY)
        self.assertTrue(out["ok"])
        self.assertEqual(out["row"]["state"], "queued")
        self.assertEqual(out["row"]["approved_at"],
                         "2026-12-31 09:00")
        self.assertEqual(out["row"]["approval_expires"],
                         "2027-01-03 09:00")
        # stamps survive a clean round-trip
        rows = app._delegate_rows(m)
        self.assertEqual(rows[0]["approval_expires"],
                         "2027-01-03 09:00")
        cps = app.authority_checkpoints(m, now=DAY)
        self.assertEqual(cps["undoable"], 1)
        self.assertEqual(cps["rows"][0]["options"],
                         ["unapprove", "cancel"])
        out = app.authority_decide(m, rid, "unapprove",
                                   now=DAY)
        self.assertTrue(out["ok"])
        self.assertEqual(out["row"]["state"],
                         "waiting_approval")
        self.assertFalse(out["row"]["approved"])
        self.assertNotIn("approval_expires", out["row"])
    def test_expired_approval_never_runs(self):
        m = me()
        rid = app.delegate_enqueue(m, "pay the rent",
                                   now=DAY)["row"]["id"]
        app.authority_decide(m, rid, "approve", now=DAY)
        later = DAY + timedelta(hours=73)
        cps = app.authority_checkpoints(m, now=later)
        self.assertEqual(cps["expired"], 1)
        out = app.delegate_run(m, now=later)
        self.assertEqual(out.get("approval_expired"), [rid])
        self.assertEqual(out["ran"], [])
        row = app._delegate_rows(m)[0]
        self.assertEqual(row["state"], "waiting_approval")
        self.assertFalse(row["approved"])
        self.assertEqual(row["reason"], "approval_expired")
        n = app.authority_checkpoints(m, now=later)["next"]
        self.assertIn("expired", n["why"])
    def test_forged_expiry_clamped_and_legacy_named(self):
        m = me()
        m["delegate_ledger"] = [{
            "id": "d-forged1", "text": "pay the rent",
            "state": "queued", "authority_required": "delegate",
            "approved": True, "approved_at": "2026-12-31 09:00",
            "approval_expires": "2030-01-01 09:00",
            "created": "2026-12-31 09:00",
            "updated": "2026-12-31 09:00"}]
        row = app._delegate_rows(m)[0]
        self.assertEqual(row["approval_expires"],
                         "2027-01-03 09:00")
        self.assertEqual(app.authority_checkpoints(
            m, now=DAY + timedelta(hours=73))["expired"], 1)
        self.assertEqual(app.authority_expire_approvals(
            m, now=DAY + timedelta(hours=73)), ["d-forged1"])
        m["delegate_ledger"] = [{
            "id": "d-legacy1", "text": "pay the rent",
            "state": "queued", "authority_required": "delegate",
            "approved": True, "created": "2026-12-31 09:00",
            "updated": "2026-12-31 09:00"}]
        cp = app.authority_checkpoints(m, now=DAY)["rows"][0]
        self.assertTrue(cp["approval_expiry_unknown"])
    def test_exact_id_only_and_bulk_refused(self):
        m = me()
        rid = app.delegate_enqueue(m, "pay the rent",
                                   now=DAY)["row"]["id"]
        out = app.authority_decide(m, "rent", "approve",
                                   now=DAY, exact=True)
        self.assertFalse(out["ok"])
        self.assertEqual(app._delegate_rows(m)[0]["state"],
                         "waiting_approval")
        reply, tool = app.delegate_chat(
            m, "approve all delegate approvals",
            "approve all delegate approvals")
        self.assertIn("won't bulk-approve", reply)
        self.assertEqual(app._delegate_rows(m)[0]["state"],
                         "waiting_approval")
        out = app.authority_decide(m, rid, "reject", now=DAY,
                                   exact=True)
        self.assertTrue(out["ok"])
        self.assertEqual(out["row"]["state"], "cancelled")
    def test_chat_checkpoint_surfaces(self):
        m = me()
        rid = app.delegate_enqueue(m, "delete the archive",
                                   now=DAY)["row"]["id"]
        reply, _ = app.delegate_chat(m, "approval checkpoints",
                                     "approval checkpoints")
        self.assertIn(rid, reply)
        self.assertIn("Why:", reply)
        reply, _ = app.delegate_chat(
            m, "approve checkpoint " + rid,
            "approve checkpoint " + rid)
        self.assertIn("not executed yet", reply)
        self.assertIn("approval expires", reply)
        reply, _ = app.delegate_chat(
            m, "undo approval delegate " + rid,
            "undo approval delegate " + rid)
        self.assertIn("approval withdrawn", reply)
    def test_brief_state_status_and_card_wiring(self):
        m = me()
        rid = app.delegate_enqueue(m, "pay the rent",
                                   now=DAY)["row"]["id"]
        b = app.frontier_brief(m, now=DAY)
        self.assertEqual(
            b["authority_checkpoints"]["waiting"], 1)
        self.assertEqual(
            b["authority_checkpoints"]["next"]["id"], rid)
        self.assertTrue(b["interrupt"])
        self.assertIn("Approval checkpoint",
                      app._brief_reply(m))
        self.assertIn("Checkpoint:",
                      app._delegate_status_text(m))
        led = app.delegate_ledger(m)
        self.assertEqual(led["checkpoints"]["waiting"], 1)
        st = app._state_of(m, "guest", False)
        self.assertEqual(
            st["authority_checkpoints"]["waiting"], 1)
        page, _gz, _etag = app._html_bundle()
        self.assertIn("data-auth-action", page)
        self.assertIn("/api/authority", page)
        self.assertIn("Undo approval", page)
        src = open(app.__file__).read()
        self.assertIn('path == "/api/authority"', src)
        self.assertIn("authority_checkpoint_status()", src)
        status = app.authority_checkpoint_status()
        self.assertFalse(status["approve_all"])
        self.assertTrue(status["exact_id_only"])
        self.assertFalse(status["live"])
    def test_authority_action_owner_door(self):
        # Seed the persisted home through the real door's home.
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("hello")["state"]["session"]
        home = app.load_home()
        scope, _owner = app.scope_of(sid, "")
        m = app._me_of(home, scope)
        m["delegate_ledger"] = []
        rid = app.delegate_enqueue(m, "pay the rent",
                                   now=DAY)["row"]["id"]
        app.save_home(home)
        with self.assertRaises(ValueError):
            app.authority_action("approve", sid, "", "rent")
        with self.assertRaises(ValueError):
            app.authority_action("approve_all", sid, "", rid)
        st = app.authority_action("approve", sid, "", rid)
        self.assertTrue(st["checkpoint_result"]["ok"])
        self.assertEqual(
            st["authority_checkpoints"]["undoable"], 1)
        st = app.authority_action("status", sid, "", "")
        self.assertTrue(st["checkpoint_result"]["ok"])
if __name__ == "__main__":
    unittest.main()
