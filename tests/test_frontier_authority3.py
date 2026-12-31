"""frontier-authority3: browser handoffs in checkpoint list."""
import base64, os, sys, tempfile, unittest
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
DAY = datetime(2026, 12, 31, 9, 0)
PNG = base64.b64encode(b"\x89PNG-fake-pixel-bytes").decode()
def me(auth="delegate", sid="scope-a"):
    return {"settings": {"proactive": True, "authority": auth},
            "tasks": [], "reminders": [], "delegate_ledger": [],
            "artifacts": [], "identity": {"name": "A"},
            "facts": [], "scope_id": sid}
class FakeEngine:
    def __init__(self, wall=True):
        self.calls = []; self.wall = wall
    def __call__(self, action, _scope="", **kw):
        self.calls.append((action, _scope, kw))
        if self.wall:
            page = {"url": "https://example.com/login",
                    "title": "Log in",
                    "text": "Log in Password",
                    "forms": [{"has_password": True}]}
        else:
            page = {"url": "https://example.com/dashboard",
                    "title": "Dashboard", "text": "Welcome back"}
        out = {"ok": True, "engine": "cdp-chrome", "page": page,
               "receipt": {"hash": "abc123receipt456",
                           "prev": "x", "steps": len(self.calls)}}
        if action == "screenshot":
            out["screenshot_png_b64"] = PNG
            out["screenshot_file"] = "shot-deadbeef1234.png"
        if action == "extract":
            out["extract"] = {"text": page["text"]}
        return out
class Unified(unittest.TestCase):
    def setUp(self):
        self._real, self._eng = app._browser_real, app._browser_engine
        app.register_browser_delegate_runner(
            app._browser_takeover_runner)
    def tearDown(self):
        app._browser_real, app._browser_engine = self._real, self._eng
        app.register_browser_delegate_runner(
            app._browser_takeover_runner)
    def fake(self, **kw):
        f = FakeEngine(**kw); app._browser_real = f
        app._browser_engine = lambda: "cdp-chrome"; return f
    def waiting(self, m, f, now=DAY):
        out = app.browser_delegate_enqueue(
            m, "open https://example.com and log in with password",
            now=now)
        rid = out["row"]["id"]
        app.delegate_transition(m, rid, "approve", now=now)
        row = app.delegate_run(m, now=now)["ran"][0]
        assert row["browser_handoff"]["state"] == "waiting_owner", row
        return rid
    def test_handoff_in_one_list_with_approval(self):
        f = self.fake(); m = me()
        rid = self.waiting(m, f)
        app.delegate_enqueue(m, "pay the rent", now=DAY)
        cps = app.authority_checkpoints(m, now=DAY)
        self.assertEqual(cps["waiting"], 2)
        self.assertEqual(cps["waiting_handoff"], 1)
        self.assertEqual(cps["waiting_approval"], 1)
        kinds = {c["id"]: c["kind"] for c in cps["rows"]}
        self.assertEqual(kinds[rid], "browser_handoff")
        hand = [c for c in cps["rows"]
                if c["kind"] == "browser_handoff"][0]
        self.assertEqual(hand["host"], "example.com")
        self.assertEqual(hand["options"],
                         ["handoff_done", "cancel"])
        self.assertIn("never types credentials", hand["why"])
        self.assertIn("never marks the job done",
                      hand["what_if_handoff_done"])
        self.assertIn("delegate browser session",
                      hand["instructions"])
        self.assertNotIn("scope_hash", hand)
        self.assertFalse(hand["live"])
        # brief / chat / status tell the same story
        b = app.frontier_brief(m, now=DAY)
        self.assertEqual(
            b["authority_checkpoints"]["waiting_handoff"], 1)
        self.assertTrue(b["interrupt"])
        reply, tool = app.delegate_chat(
            m, "approval checkpoints", "approval checkpoints")
        self.assertIn("1 browser handoff", reply)
        self.assertIn(rid, reply)
        self.assertIn("handoff done checkpoint", reply)
        self.assertIn("Browser handoff checkpoint",
                      app._delegate_status_text(m))
        st = app._state_of(m, "guest", False)
        self.assertEqual(
            st["authority_checkpoints"]["waiting_handoff"], 1)
        led = app.delegate_ledger(m)
        self.assertEqual(led["checkpoints"]["waiting"], 2)
    def test_next_and_brief_reply_when_only_handoff(self):
        f = self.fake(); m = me()
        rid = self.waiting(m, f)
        cps = app.authority_checkpoints(m, now=DAY)
        self.assertEqual(cps["next"]["id"], rid)
        self.assertEqual(cps["next"]["kind"], "browser_handoff")
        reply = app._brief_reply(m)
        self.assertIn("Handoff done", reply)
        self.assertNotIn("Tap Approve/Reject", reply)
    def test_handoff_done_attests_only_wall_still_present(self):
        f = self.fake(wall=True); m = me()
        rid = self.waiting(m, f)
        out = app.authority_decide(m, rid, "handoff_done",
                                   now=DAY, exact=True)
        self.assertTrue(out["ok"])
        self.assertEqual(out["state"], "queued")
        self.assertEqual(out["verification"],
                         "queued_not_verified")
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertNotEqual(row["state"], "done")
        self.assertEqual(row["browser_handoff"]["state"],
                         "waiting_owner")
        cps = app.authority_checkpoints(m, now=DAY)
        self.assertEqual(cps["waiting_handoff"], 1)
        self.assertIn("did not verify", cps["next"]["why"])
    def test_chat_handoff_done_verified_completes(self):
        f = self.fake(wall=True); m = me()
        rid = self.waiting(m, f)
        f.wall = False
        reply, tool = app.delegate_chat(
            m, "handoff done checkpoint " + rid,
            "handoff done checkpoint " + rid)
        self.assertEqual(tool, "authority.handoff_done")
        self.assertIn("verified", reply)
        row = app._delegate_rows(m)[0]
        self.assertEqual(row["state"], "done")
        self.assertEqual(
            app.authority_checkpoints(m, now=DAY)["waiting"], 0)
        self.assertNotIn("type", [c[0] for c in f.calls])
    def test_approve_on_handoff_refused_and_exact_id(self):
        f = self.fake(); m = me()
        rid = self.waiting(m, f)
        out = app.authority_decide(m, rid, "approve", now=DAY,
                                   exact=True)
        self.assertFalse(out["ok"])
        self.assertEqual(out["reason"], "handoff_not_approval")
        out = app.authority_decide(m, "example", "handoff_done",
                                   now=DAY, exact=True)
        self.assertFalse(out["ok"])
        row = app._delegate_rows(m)[0]
        self.assertEqual(row["browser_handoff"]["state"],
                         "waiting_owner")
    def test_expired_approval_cannot_attest_reapprove_path(self):
        f = self.fake(); m = me()
        rid = self.waiting(m, f)
        later = DAY + timedelta(hours=73)
        cp = app.authority_checkpoints(m, now=later)["next"]
        self.assertTrue(cp["approval_expired"])
        self.assertEqual(cp["options"], ["approve", "cancel"])
        out = app.authority_decide(m, rid, "handoff_done",
                                   now=later, exact=True)
        self.assertFalse(out["ok"])
        self.assertEqual(out["reason"], "approval_expired")
        out = app.authority_decide(m, rid, "approve",
                                   now=later, exact=True)
        self.assertTrue(out["ok"])
        self.assertEqual(out["row"]["state"], "queued")
        # run returns to waiting with fresh approval
        row = app.delegate_run(m, now=later)["ran"][0]
        self.assertEqual(row["browser_handoff"]["state"],
                         "waiting_owner")
        cp = app.authority_checkpoints(m, now=later)["next"]
        self.assertEqual(cp["options"],
                         ["handoff_done", "cancel"])
    def test_cancel_releases_handoff_card_routing(self):
        f = self.fake(); m = me()
        rid = self.waiting(m, f)
        self.assertEqual(len(app._browser_waiting_handoffs(m)), 1)
        reply, _ = app.delegate_chat(
            m, "cancel checkpoint " + rid,
            "cancel checkpoint " + rid)
        self.assertIn("released", reply)
        row = app._delegate_rows(m)[0]
        self.assertEqual(row["state"], "cancelled")
        self.assertNotIn("browser_handoff", row)
        self.assertEqual(app._browser_waiting_handoffs(m), [])
        self.assertEqual(
            app.authority_checkpoints(m, now=DAY)["waiting"], 0)
    def test_forged_handoff_earns_no_checkpoint(self):
        m = me()
        out = app.browser_delegate_enqueue(
            m, "search for trains on example.com", now=DAY)
        m["delegate_ledger"][0]["state"] = "blocked"
        m["delegate_ledger"][0]["browser_handoff"] = {
            "state": "waiting_owner", "step": 0,
            "host": "example.com"}
        cps = app.authority_checkpoints(m, now=DAY)
        self.assertEqual(cps["waiting_handoff"], 0)
        res = app.authority_decide(
            m, out["row"]["id"], "handoff_done", now=DAY,
            exact=True)
        self.assertFalse(res["ok"])
    def test_stale_handoff_and_status_and_card(self):
        f = self.fake(); m = me()
        rid = self.waiting(m, f, now=DAY - timedelta(days=3))
        cp = app.authority_checkpoints(m, now=DAY)["next"]
        self.assertTrue(cp["stale"])
        self.assertGreater(cp["age_hours"], 48)
        status = app.authority_checkpoint_status()
        self.assertEqual(status["version"],
                         "approval-checkpoints-v3")
        self.assertTrue(status["includes_browser_handoffs"])
        self.assertTrue(status["attestation_never_marks_done"])
        self.assertFalse(status["approve_all"])
        self.assertFalse(status["live"])
        page, _gz, _etag = app._html_bundle()
        self.assertIn("data-auth3-action", page)
        self.assertIn("Handoff done — verify", page)
        self.assertIn("browser handoff waiting on you", page)
    def test_owner_door_handoff_done_verifies(self):
        f = self.fake(wall=True)
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("hello")["state"]["session"]
        home = app.load_home()
        scope, _owner = app.scope_of(sid, "")
        m = app._me_of(home, scope)
        m["delegate_ledger"] = []
        m["scope_id"] = "scope-a"
        m.setdefault("settings", {})["authority"] = "delegate"
        rid = self.waiting(m, f)
        app.save_home(home)
        # substring id refused at the door
        with self.assertRaises(ValueError):
            app.authority_action("handoff_done", sid, "",
                                 "example")
        # wall still present: attests, verifies, back to waiting
        st = app.authority_action("handoff_done", sid, "", rid)
        self.assertEqual(st["checkpoint_result"]["verification"],
                         "not_verified")
        self.assertEqual(
            st["authority_checkpoints"]["waiting_handoff"], 1)
        # owner finishes; door verifies and completes
        f.wall = False
        st = app.authority_action("handoff_done", sid, "", rid)
        self.assertEqual(st["checkpoint_result"]["verification"],
                         "verified_done")
        self.assertEqual(
            st["authority_checkpoints"]["waiting_handoff"], 0)
    def test_owner_door_engine_unavailable_stays_waiting(self):
        f = self.fake(wall=True)
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("hello")["state"]["session"]
        home = app.load_home()
        scope, _owner = app.scope_of(sid, "")
        m = app._me_of(home, scope)
        m["delegate_ledger"] = []
        m["scope_id"] = "scope-a"
        m.setdefault("settings", {})["authority"] = "delegate"
        rid = self.waiting(m, f)
        app.save_home(home)
        app._browser_engine = lambda: "fetch"
        with self.assertRaises(ValueError):
            app.authority_action("handoff_done", sid, "", rid)
        home = app.load_home()
        m2 = app._me_of(home, scope)
        self.assertEqual(
            app.authority_checkpoints(m2)["waiting_handoff"], 1)
if __name__ == "__main__":
    unittest.main()
