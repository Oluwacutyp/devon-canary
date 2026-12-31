"""frontier-browser6: browser delegation checkpoints UX."""
import base64, json, os, sys, tempfile, unittest
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
DAY = datetime(2026, 12, 31, 9, 0)


def me(auth="delegate", sid="scope-a"):
    return {"settings": {"proactive": True, "authority": auth},
            "tasks": [], "reminders": [], "delegate_ledger": [],
            "artifacts": [], "identity": {"name": "A"},
            "facts": [], "scope_id": sid, "chats": [],
            "chat": [], "browser": {"cookies": {},
                                    "history": [],
                                    "last": None}}


class FakeEngine:
    def __call__(self, action, *args, _scope="", **kw):
        page = {"url": "https://example.com/login",
                "title": "Log in", "text": "Log in Password",
                "forms": [{"has_password": True}]}
        out = {"ok": True, "engine": "cdp-chrome",
               "page": page,
               "tabs": [{"url": page["url"],
                         "title": page["title"],
                         "active": True}],
               "receipt": {"hash": "abc123receipt456",
                           "prev": "x", "steps": 1}}
        if action == "screenshot":
            out["screenshot_png_b64"] = base64.b64encode(
                b"\x89PNG-fake").decode()
            out["screenshot_file"] = "shot-deadbeef1234.png"
        return out


class BrowserCheckpoints(unittest.TestCase):
    def setUp(self):
        self._real = app._browser_real
        self._eng = app._browser_engine
        self._load = app.load_home
        self._save = app.save_home
        self._scope_of = app.scope_of
        self._sessions = dict(app._BROWSER_SESSIONS)
        app.register_browser_delegate_runner(
            app._browser_takeover_runner)
        self.saved = []

    def tearDown(self):
        app._browser_real = self._real
        app._browser_engine = self._eng
        app.load_home = self._load
        app.save_home = self._save
        app.scope_of = self._scope_of
        app._BROWSER_SESSIONS.clear()
        app._BROWSER_SESSIONS.update(self._sessions)
        app.register_browser_delegate_runner(
            app._browser_takeover_runner)

    def waiting(self, m=None):
        app._browser_real = FakeEngine()
        app._browser_engine = lambda: "cdp-chrome"
        m = m if m is not None else me()
        out = app.browser_delegate_enqueue(
            m, "open https://example.com and log in with "
               "password", now=DAY)
        app.delegate_transition(m, out["row"]["id"],
                                "approve", now=DAY)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        assert row["browser_handoff"]["state"] == \
            "waiting_owner", row
        home = {"scopes": {"owner": m}}
        app.load_home = lambda: home
        app.save_home = lambda h: self.saved.append(
            json.loads(json.dumps(h)))
        app.scope_of = lambda s, k: ("owner", True)
        return home, m, out["row"]["id"]

    def test_descriptor_handoff_full(self):
        home, m, rid = self.waiting()
        cps = app.browser_checkpoint_descriptors(
            m, now=DAY + timedelta(hours=60))
        self.assertEqual(cps["version"],
                         "browser-checkpoints-v1")
        self.assertEqual(cps["waiting"], 1)
        self.assertEqual(cps["waiting_handoff"], 1)
        cp = cps["next"]
        self.assertEqual(cp["id"], rid)
        self.assertEqual(cp["kind"], "browser_handoff")
        self.assertEqual(cp["host"], "example.com")
        self.assertEqual(cp["options"],
                         ["handoff_done", "cancel"])
        self.assertTrue(cp["stale"])
        self.assertEqual(cp["age_hours"], 60.0)
        self.assertIn("never marks", cp["what_if_handoff_done"])
        self.assertIn("not your own tab", cp["instructions"])
        self.assertEqual(cp["decide_door"], "/api/authority")
        self.assertTrue(cp["exact_id_only"])
        self.assertFalse(cp["bulk"])
        self.assertFalse(cps["live"])
        self.assertIn("handoff", cp["plan_actions"])

    def test_waiting_approval_browser_row(self):
        m = me(auth="observe")
        out = app.browser_delegate_enqueue(
            m, "open https://example.com and submit the form",
            now=DAY)
        cps = app.browser_checkpoint_descriptors(m, now=DAY)
        self.assertEqual(cps["waiting_approval"], 1)
        cp = cps["next"]
        self.assertEqual(cp["id"], out["row"]["id"])
        self.assertEqual(cp["options"], ["approve", "reject"])
        self.assertIn("Queues only", cp["what_if_approve"])

    def test_non_browser_and_forged_excluded(self):
        m = me(auth="observe")
        app.delegate_enqueue(m, "pay the invoice", now=DAY)
        home, m2, rid = self.waiting(me())
        # forge: strip the handoff plan step
        for r in m2["delegate_ledger"]:
            if r["id"] == rid:
                r["browser_plan"] = [
                    {"action": "navigate",
                     "url": "https://example.com"}]
        self.assertEqual(
            app.browser_checkpoint_descriptors(m)["rows"], [])
        self.assertEqual(
            app.browser_checkpoint_descriptors(m2)["rows"], [])

    def test_status_card_route_and_state_brief(self):
        home, m, rid = self.waiting()
        st = app.browser_delegate_status(m)
        self.assertEqual(st["checkpoints"]["waiting"], 1)
        self.assertEqual(
            st["card_route"]["checkpoint"]["id"], rid)
        state = app._state_of(m, "owner", True)
        self.assertEqual(
            state["browser_checkpoints"]["next"]["id"], rid)
        brief = app.frontier_brief(m, now=DAY)
        self.assertEqual(
            brief["browser_checkpoints"]["next"]["id"], rid)
        self.assertEqual(
            brief["browser_checkpoints"]["waiting_handoff"], 1)

    def test_browser_action_out_and_card_checkpoint(self):
        home, m, rid = self.waiting()
        out = app.browser_action("status")
        self.assertEqual(out["checkpoint"]["id"], rid)
        self.assertEqual(
            out["card"]["checkpoint"]["id"], rid)
        self.assertEqual(
            out["delegate_handoff"]["checkpoint"]["options"],
            ["handoff_done", "cancel"])
        self.assertEqual(
            out["browser_checkpoints"]["waiting"], 1)

    def test_cancel_via_authority_door_clears(self):
        home, m, rid = self.waiting()
        out = app.authority_decide(m, rid, "cancel", exact=True)
        self.assertTrue(out["ok"])
        self.assertEqual(
            app.browser_checkpoint_descriptors(m)["waiting"], 0)
        st = app.browser_delegate_status(m)
        self.assertFalse(st["card_route"]["routed"])

    def test_chat_and_health(self):
        home, m, rid = self.waiting()
        text, tool = app.delegate_chat(
            m, "browser checkpoints", "browser checkpoints")
        self.assertEqual(tool, "delegate.browser_checkpoint")
        self.assertIn(rid, text)
        self.assertIn("never your own tab", text)
        self.assertIn("handoff_done", text)
        empty, _ = app.delegate_chat(
            me(), "browser checkpoints", "browser checkpoints")
        self.assertIn("No browser checkpoints", empty)
        st = app.authority_checkpoint_status()
        self.assertEqual(st["version"],
                         "approval-checkpoints-v3")
        bc = st["browser_checkpoints"]
        self.assertEqual(bc["version"],
                         "browser-checkpoints-v1")
        self.assertTrue(bc["takeover_same_session"])
        self.assertFalse(bc["takeover_opens_owner_tab"])
        self.assertFalse(bc["live"])

    def test_expired_approval_fresh_options_decide(self):
        m = me(auth="delegate")
        out = app.browser_delegate_enqueue(
            m, "open https://example.com and submit the form",
            now=DAY)
        rid = out["row"]["id"]
        app.delegate_transition(m, rid, "approve", now=DAY)
        later = DAY + timedelta(hours=80)
        cps = app.browser_checkpoint_descriptors(m, now=later)
        self.assertEqual(cps["expired"], 1)
        self.assertEqual(cps["rows"][0]["options"],
                         ["approve", "reject"])
        self.assertIn("expired", cps["rows"][0]["why"])
        # substring ref still refused, nothing decided
        bad = app.authority_decide(m, rid[:4], "approve",
                                   now=later, exact=True)
        self.assertFalse(bad["ok"])
        ok = app.authority_decide(m, rid, "approve",
                                  now=later, exact=True)
        self.assertTrue(ok["ok"], ok)
        self.assertEqual(ok["row"]["state"], "queued")
        self.assertEqual(
            app.browser_checkpoint_descriptors(
                m, now=later)["expired"], 0)

    def test_shell_panel_and_takeover_same_session(self):
        page = app._html_bundle()[0]
        self.assertIn("data-bcp-action", page)
        self.assertIn("browser-checkpoint", page)
        self.assertIn("/api/authority", page)
        self.assertIn("not your own tab", page)
        # appended override replaces the owner-tab takeover:
        # the last browser-takeover handler must not window.open
        tail = page.rsplit("browser-takeover", 1)[-1]
        self.assertNotIn("window.open", tail)
        self.assertIn("same delegate session", tail)


if __name__ == "__main__":
    unittest.main()
