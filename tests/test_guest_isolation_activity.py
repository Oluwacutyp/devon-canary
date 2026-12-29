import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app


class GuestIsolationActivity(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE):
            os.remove(app.HOME_FILE)

    def test_guest_never_sees_owner_github(self):
        for kind in ("repos", "issues", "prs"):
            out = app.tool_github(kind, owner=False)
            self.assertIn("owner-scoped", out)
            self.assertNotIn("Oluwacutyp", out)
            self.assertNotIn("mock-private", out)
        owner_out = app.tool_github("repos", owner=True)
        self.assertIn("GitHub @", owner_out)

    def test_fresh_guest_home_empty_and_isolated(self):
        a = app.chat("remember that my dog is Bingo")
        sid = a["state"]["session"]
        app.chat("add task: secret errand", sid)
        fresh = app.personal_state("guessable-fresh")
        self.assertNotIn("Bingo", str(fresh["facts"]))
        self.assertNotIn("secret errand", str(fresh["tasks"]))
        self.assertEqual(fresh["counts"]["artifacts"], 0)
        self.assertEqual(fresh["counts"]["jobs"], 0)

    def test_job_lands_in_activity_with_receipt(self):
        me = app._blank()
        job = {"t": "2026-12-29 09:00 UTC", "door": "money",
               "status": "partial", "receipt": "a" * 16,
               "summary": "Asked for the amount"}
        app._record_job(me, job)
        app._record_job(me, dict(job))  # exactly once
        self.assertEqual(len(me["jobs"]), 1)
        feed = app._activity_feed(me)
        hits = [x for x in feed if "a" * 16 in x["text"]]
        self.assertEqual(len(hits), 1)
        self.assertIn("money partial", hits[0]["text"])

    def test_activity_backfills_legacy_job_receipts(self):
        me = app._blank()
        me["jobs"] = [{"t": "2026-12-29 08:00 UTC", "door": "day",
                       "status": "complete", "receipt": "b" * 16,
                       "summary": "Day planned"}]
        st = app._state_of(me, "guest:test", False)
        self.assertTrue(any("b" * 16 in x["text"]
                            for x in st["activity"]))
        self.assertGreaterEqual(st["counts"]["activity"], 1)

    def test_money_door_no_amount_partial_asks_inline(self):
        me = app._blank()
        reply, tool, job = app.messy_job(
            me, "Money desk: help me save up for a goal in 30 days",
            False)
        self.assertEqual(job["status"], "partial")
        self.assertIn("How much are you saving toward", reply)
        self.assertIn("which currency", reply)
        self.assertNotIn("Naira", reply)
        # deliverable inline in chat, not only in Artifacts
        self.assertIn("# Money plan", reply)
        # and the receipt is in Activity
        feed = app._activity_feed(me)
        self.assertTrue(any(job["receipt"] in x["text"]
                            for x in feed))

    def test_money_door_with_amount_shows_arithmetic_inline(self):
        me = app._blank()
        me["identity"] = {"currency": "USD"}
        reply, tool, job = app.messy_job(
            me, "Money desk: save 90000 in 30 days", False)
        self.assertIn("3,000", reply)
        self.assertIn("# Money plan", reply)

    def test_repo_door_guest_partial_no_owner_repos(self):
        me = app._blank()
        reply, tool, job = app.messy_job(
            me, "Repo rescue: check my repos and open issues", False)
        self.assertEqual(job["status"], "partial")
        self.assertNotIn("Oluwacutyp", reply + str(job))

    def test_auth_session_without_expiry_never_opens_scope(self):
        import hashlib
        home = app.load_home()
        tok = "auth.no-expiry-token"
        home["auth_sessions"] = {
            hashlib.sha256(tok.encode()).hexdigest():
                {"scope": "user:victim", "username": "victim"}}
        app.save_home(home)
        scope, owner = app.scope_of(tok, "")
        self.assertTrue(scope.startswith("guest:"))
        self.assertFalse(owner)

    def test_door_clicks_start_fresh_chat(self):
        html = app.PAGE if hasattr(app, "PAGE") else ""
        if not html:
            with open(os.path.join(os.path.dirname(
                    os.path.dirname(os.path.abspath(__file__))),
                    "app.py")) as f:
                html = f.read()
        self.assertIn("async function doorSend(msg)", html)
        self.assertIn('onclick="doorSend(\'Do my day:', html)
        self.assertIn("doorSend(b.dataset.door)", html)


if __name__ == "__main__":
    unittest.main()
