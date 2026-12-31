"""frontier-browser4: browser-card delegate-scope routing."""
import base64, json, os, sys, tempfile, threading, unittest
from datetime import datetime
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
            "facts": [], "scope_id": sid, "chats": [],
            "chat": [], "browser": {"cookies": {},
                                    "history": [],
                                    "last": None}}


class FakeEngine:
    def __init__(self, wall=True):
        self.calls = []
        self.wall = wall

    def __call__(self, action, *args, _scope="", **kw):
        self.calls.append((action, _scope, args, kw))
        if self.wall:
            page = {"url": "https://example.com/login",
                    "title": "Log in",
                    "text": "Log in Password",
                    "forms": [{"has_password": True}]}
        else:
            page = {"url": "https://example.com/dashboard",
                    "title": "Dashboard", "text": "Welcome"}
        out = {"ok": True, "engine": "cdp-chrome",
               "page": page, "tabs": [{
                   "url": page["url"], "title": page["title"],
                   "active": True}],
               "receipt": {"hash": "abc123receipt456",
                           "prev": "x",
                           "steps": len(self.calls)}}
        if action == "screenshot":
            out["screenshot_png_b64"] = PNG
            out["screenshot_file"] = "shot-deadbeef1234.png"
        if action == "extract":
            out["extract"] = {"text": page["text"]}
        return out


class FakeSess:
    def __init__(self, url, title):
        self.tabs = [{"url": url, "title": title,
                      "favicon": "", "loading": False,
                      "scroll_y": 0}]
        self.active = 0
        self.log = [{"action": "navigate", "detail": url,
                     "ok": True, "ms": 1, "hash": "h1"}]
        self.lock = threading.Lock()
        self.pending = {"token": "tok-delegate"}

    def snapshot(self):
        return {"url": self.tabs[0]["url"],
                "title": self.tabs[0]["title"],
                "text": "delegate page"}


class CardRouting(unittest.TestCase):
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

    def fake(self, wall=True):
        f = FakeEngine(wall=wall)
        app._browser_real = f
        app._browser_engine = lambda: "cdp-chrome"
        return f

    def waiting_home(self, f, m=None):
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
        app.save_home = lambda h: self.saved.append(h)
        app.scope_of = lambda s, k: ("owner", True)
        return home, m, out["row"]["id"]

    def delegate_scope(self, m):
        return app._browser_delegate_scope(m)

    def test_status_shows_delegate_not_owner(self):
        f = self.fake()
        home, m, rid = self.waiting_home(f)
        dscope = self.delegate_scope(m)
        app._BROWSER_SESSIONS[dscope] = FakeSess(
            "https://example.com/login", "Delegate login")
        app._BROWSER_SESSIONS["owner"] = FakeSess(
            "https://owner.example/", "Owner page")
        f.calls.clear()
        out = app.browser_action("status")
        self.assertEqual(out["page"]["url"],
                         "https://example.com/login")
        self.assertEqual(out["delegate_handoff"]["row_id"],
                         rid)
        self.assertTrue(out["delegate_handoff"]["routed"])
        self.assertIn("browser handoff done " + rid,
                      out["card"]["takeover"]["instructions"])
        self.assertEqual(
            out["card"]["delegate_handoff"]["row_id"], rid)
        self.assertEqual(f.calls, [])  # read-only status
        persisted = app._bdeck.persisted_card(out["card"])
        self.assertEqual(
            persisted["delegate_handoff"]["row_id"], rid)
        self.assertNotIn("confirm_token", persisted)

    def test_controls_drive_delegate_scope_only(self):
        f = self.fake()
        home, m, rid = self.waiting_home(f)
        dscope = self.delegate_scope(m)
        f.calls.clear()
        out = app.browser_action(
            "click", text="Continue")
        app.browser_action("type", selector="#user",
                           text="Username", value="ada")
        app.browser_action("key", key="Enter")
        app.browser_action("screenshot")
        app.browser_action("tab_switch", tab=0)
        scopes = {c[1] for c in f.calls}
        self.assertEqual(scopes, {dscope})
        self.assertNotIn("owner", scopes)
        type_kw = [c for c in f.calls
                   if c[0] == "type"][0][3]
        self.assertEqual(type_kw["fields"]["value"], "ada")
        self.assertEqual(out["card"]["delegate_handoff"]
                         ["state"], "waiting_owner")

    def test_devon_driven_and_destructive_pause_named(self):
        f = self.fake()
        home, m, rid = self.waiting_home(f)
        f.calls.clear()
        for act in ("navigate", "search", "submit", "task",
                    "clear", "cookies", "close"):
            with self.assertRaises(ValueError) as cm:
                app.browser_action(
                    act, url="https://example.com/",
                    text="x")
            self.assertIn("browser_handoff_waiting",
                          str(cm.exception))
        self.assertEqual(f.calls, [])

    def test_no_waiting_owner_path_unchanged(self):
        f = self.fake()
        m = me()
        home = {"scopes": {"owner": m}}
        app.load_home = lambda: home
        app.save_home = lambda h: self.saved.append(h)
        app.scope_of = lambda s, k: ("owner", True)
        out = app.browser_action("screenshot")
        self.assertNotIn("delegate_handoff", out)
        self.assertNotIn("delegate_handoff", out["card"])
        # original inner path: real called positionally with
        # session/owner_key, never the delegate scope
        self.assertTrue(f.calls)
        self.assertNotEqual(f.calls[0][1],
                            self.delegate_scope(m))

    def test_forged_row_and_scope_mismatch_refused(self):
        f = self.fake()
        home, m, rid = self.waiting_home(f)
        f.calls.clear()
        with self.assertRaises(ValueError):
            app.browser_action("click", text="x",
                               _delegate_row="d-forged")
        self.assertEqual(f.calls, [])
        # corrupt persisted hash: routing refuses wrong session
        m["delegate_ledger"][0]["browser_handoff"][
            "scope_hash"] = "0" * 16
        with self.assertRaises(ValueError) as cm:
            app.browser_action("status")
        self.assertIn("scope_mismatch", str(cm.exception))
        self.assertEqual(f.calls, [])

    def test_other_home_waiting_does_not_route(self):
        f = self.fake()
        home, m, rid = self.waiting_home(f)
        # caller is a different home with no waiting row
        home["scopes"]["guest:x"] = me(sid="scope-b")
        app.scope_of = lambda s, k: ("guest:x", False)
        f.calls.clear()
        out = app.browser_action("screenshot")
        self.assertNotIn("delegate_handoff", out)
        self.assertNotEqual(
            f.calls[0][1], self.delegate_scope(m))

    def test_resume_attests_verifies_done(self):
        f = self.fake(wall=True)
        home, m, rid = self.waiting_home(f)
        f.wall = False  # owner finished in delegate session
        out = app.browser_action("resume")
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["delegate_result"]["state"],
                         "done")
        self.assertEqual(out["delegate_handoff"]["state"],
                         "done")
        row = app._delegate_rows(m)[0]
        self.assertEqual(row["state"], "done")
        self.assertIn("browser-handoff:",
                      row["receipt"]["proof_ref"])
        self.assertTrue(self.saved)

    def test_resume_wall_still_present_repauses(self):
        f = self.fake(wall=True)
        home, m, rid = self.waiting_home(f)
        f.calls.clear()
        out = app.browser_action("resume")
        self.assertFalse(out["ok"])
        self.assertIn("browser_handoff_still_required",
                      out["error"])
        row = app._delegate_rows(m)[0]
        self.assertEqual(row["browser_handoff"]["state"],
                         "waiting_owner")
        actions = [c[0] for c in f.calls]
        self.assertEqual(actions[-1], "takeover")
        self.assertEqual({c[1] for c in f.calls},
                         {self.delegate_scope(m)})

    def test_engine_unavailable_no_fallback(self):
        f = self.fake()
        home, m, rid = self.waiting_home(f)
        app._browser_engine = lambda: "fetch-fallback"
        f.calls.clear()
        with self.assertRaises(ValueError) as cm:
            app.browser_action("click", text="Continue")
        self.assertIn("engine_unavailable",
                      str(cm.exception))
        out = app.browser_action("status")
        self.assertFalse(out["ok"])
        self.assertIn("engine_unavailable", out["error"])
        self.assertEqual(f.calls, [])

    def test_brain_goal_blocked_and_status_card_route(self):
        f = self.fake()
        home, m, rid = self.waiting_home(f)
        f.calls.clear()
        out = app._browser_brain_goal(
            "log in for me", m, "owner")
        self.assertEqual(out["goal_status"],
                         "needs_handoff")
        self.assertIn(rid, out["answer"])
        self.assertEqual(f.calls, [])
        st = app.browser_delegate_status(m)
        self.assertTrue(st["card_route"]["routed"])
        self.assertEqual(st["card_route"]["row_id"], rid)

    def test_confirm_cancel_delegate_pending(self):
        f = self.fake()
        home, m, rid = self.waiting_home(f)
        dscope = self.delegate_scope(m)
        dsess = FakeSess("https://example.com/login", "L")
        osess = FakeSess("https://owner.example/", "O")
        app._BROWSER_SESSIONS[dscope] = dsess
        app._BROWSER_SESSIONS["owner"] = osess
        f.calls.clear()
        app.browser_action("confirm", token="tok-delegate")
        self.assertEqual(f.calls[0][0], "confirm")
        self.assertEqual(f.calls[0][1], dscope)
        self.assertEqual(f.calls[0][3]["token"],
                         "tok-delegate")
        app.browser_action("cancel")
        self.assertIsNone(dsess.pending)
        self.assertIsNotNone(osess.pending)

    def test_persist_card_appends_owner_chat_turn(self):
        f = self.fake()
        home, m, rid = self.waiting_home(f)
        out = app.browser_action(
            "screenshot", _persist_card=True,
            _chat_id="chat-1")
        self.assertEqual(out["chat_total"], 1)
        turn = m["chat"][-1]
        self.assertEqual(
            turn["browser_card"]["delegate_handoff"]
            ["row_id"], rid)
        self.assertEqual(
            turn["browser_card"]["screenshot_png_b64"], "")


if __name__ == "__main__":
    unittest.main()
