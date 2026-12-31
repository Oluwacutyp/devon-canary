"""frontier-browser5: owner credential-entry door."""
import base64, hashlib, json, os, sys, tempfile, threading, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
DAY = datetime(2026, 12, 31, 9, 0)
SECRET = "Tr0ub4dor&3-owner-only"


def me(auth="delegate", sid="scope-a"):
    return {"settings": {"proactive": True, "authority": auth},
            "tasks": [], "reminders": [], "delegate_ledger": [],
            "artifacts": [], "identity": {"name": "A"},
            "facts": [], "scope_id": sid, "chats": [],
            "chat": [], "browser": {"cookies": {},
                                    "history": [],
                                    "last": None}}


class FakeEngine:
    def __init__(self):
        self.calls = []

    def __call__(self, action, *args, _scope="", **kw):
        self.calls.append((action, _scope, args, kw))
        page = {"url": "https://example.com/login",
                "title": "Log in", "text": "Log in Password",
                "forms": [{"has_password": True}]}
        out = {"ok": True, "engine": "cdp-chrome",
                "page": page,
                "tabs": [{"url": page["url"],
                          "title": page["title"],
                          "active": True}],
                "receipt": {"hash": "abc123receipt456",
                            "prev": "x",
                            "steps": len(self.calls)}}
        if action == "screenshot":
            out["screenshot_png_b64"] = base64.b64encode(
                b"\x89PNG-fake").decode()
            out["screenshot_file"] = "shot-deadbeef1234.png"
        return out


class FakeCDP:
    def __init__(self):
        self.calls = []

    def call(self, method, params=None, session=None,
             timeout=None):
        self.calls.append((method, params, session))
        return {}


class FakeSess:
    def __init__(self, facts):
        self.tabs = [{"url": "https://example.com/login",
                      "title": "Log in", "favicon": "",
                      "loading": False, "scroll_y": 0,
                      "session": "sess-1"}]
        self.active = 0
        self.log = [{"action": "navigate",
                     "detail": "https://example.com/login",
                     "intent": "navigate", "ok": True,
                     "ms": 1, "hash": "h1", "prev": "genesis",
                     "before": "", "after":
                     "https://example.com/login"}]
        self.lock = threading.RLock()
        self.pending = None
        self.cdp = FakeCDP()
        self.facts = facts
        self.probes = []

    @property
    def tab(self):
        return self.tabs[self.active]

    def _eval(self, expr, timeout=20):
        self.probes.append(expr)
        return dict(self.facts)

    def receipt(self, action, detail, ms, ok=True, before="",
                after="", intent="", tab=None):
        prev = self.log[-1]["hash"] if self.log else "genesis"
        row = {"n": len(self.log) + 1, "action": action,
               "detail": str(detail)[:240],
               "intent": str(intent or detail)[:240],
               "before": before, "after": after, "tab": 0,
               "ms": int(ms), "ok": ok, "t": "t", "prev": prev}
        row["hash"] = hashlib.sha256(
            json.dumps(row, sort_keys=True).encode()
        ).hexdigest()[:24]
        self.log = (self.log + [row])[-100:]
        return row

    def snapshot(self):
        raise AssertionError(
            "credential door must not snapshot/screenshot")


class CredentialDoor(unittest.TestCase):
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
        app._BROWSER_BRAIN_ACTIVE.on = False
        app.register_browser_delegate_runner(
            app._browser_takeover_runner)

    def waiting_home(self, m=None):
        f = FakeEngine()
        app._browser_real = f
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
        return home, m, out["row"]["id"], f

    def install_sess(self, m, facts):
        sess = FakeSess(facts)
        app._BROWSER_SESSIONS[
            app._browser_delegate_scope(m)] = sess
        return sess

    def test_enters_focused_password_never_stored(self):
        home, m, rid, f = self.waiting_home()
        sess = self.install_sess(
            m, {"tag": "input", "type": "password",
                "autocomplete": "current-password"})
        out = app.browser_action(
            "credential_type", value=SECRET,
            _persist_card=True, _chat_id="")
        self.assertTrue(out["ok"])
        self.assertTrue(out["credential_entered"])
        inserts = [c for c in sess.cdp.calls
                   if c[0] == "Input.insertText"]
        self.assertEqual(len(inserts), 1)
        self.assertEqual(inserts[0][1], {"text": SECRET})
        self.assertEqual(inserts[0][2], "sess-1")
        # value nowhere: out, card, log, receipt, home, saved
        blob = json.dumps(out) + json.dumps(home) + \
            json.dumps(self.saved) + json.dumps(sess.log)
        self.assertNotIn(SECRET, blob)
        self.assertNotIn("screenshot_png_b64", out)
        self.assertEqual(out["card"]["screenshot_png_b64"], "")
        self.assertEqual(out["card"]["screenshot_kind"], "none")
        self.assertEqual(
            out["delegate_handoff"]["credential_entry"]
            ["stored"], False)
        self.assertEqual(
            out["card"]["delegate_handoff"]
            ["credential_entry"]["logged"], False)
        self.assertIn("not stored", out["steps"][0]["detail"])

    def test_persist_card_turn_has_no_value(self):
        home, m, rid, f = self.waiting_home()
        # give owner a chat to persist into
        m["chats"] = [{"id": "c1", "title": "t",
                       "messages": [], "updated": ""}]
        sess = self.install_sess(
            m, {"tag": "input", "type": "password",
                "autocomplete": ""})
        out = app.browser_action(
            "credential_type", value=SECRET,
            _persist_card=True, _chat_id="c1")
        self.assertTrue(out["ok"])
        self.assertNotIn(SECRET, json.dumps(self.saved))
        self.assertNotIn(SECRET, json.dumps(out))

    def test_one_time_code_field_allowed(self):
        home, m, rid, f = self.waiting_home()
        sess = self.install_sess(
            m, {"tag": "input", "type": "text",
                "autocomplete": "one-time-code"})
        out = app.browser_action("credential_type",
                                 value="123456")
        self.assertTrue(out["ok"])
        self.assertEqual(
            [c[1] for c in sess.cdp.calls
             if c[0] == "Input.insertText"],
            [{"text": "123456"}])
        self.assertNotIn("123456", json.dumps(out))

    def test_selector_focuses_credential_field(self):
        home, m, rid, f = self.waiting_home()
        sess = self.install_sess(
            m, {"tag": "input", "type": "password",
                "autocomplete": "new-password"})
        out = app.browser_action(
            "credential_type", value=SECRET,
            selector="#pw")
        self.assertTrue(out["ok"])
        self.assertIn("#pw", sess.probes[0])
        self.assertIn("el.focus()", sess.probes[0])

    def test_non_credential_field_refused(self):
        home, m, rid, f = self.waiting_home()
        sess = self.install_sess(
            m, {"tag": "input", "type": "text",
                "autocomplete": "username"})
        with self.assertRaises(ValueError) as cm:
            app.browser_action("credential_type",
                               value=SECRET)
        self.assertIn("browser_credential_field_required",
                      str(cm.exception))
        self.assertEqual(sess.cdp.calls, [])

    def test_no_handoff_refused(self):
        app._browser_engine = lambda: "cdp-chrome"
        m = me()
        home = {"scopes": {"owner": m}}
        app.load_home = lambda: home
        app.scope_of = lambda s, k: ("owner", True)
        with self.assertRaises(ValueError) as cm:
            app.browser_action("credential_type",
                               value=SECRET)
        self.assertIn("browser_credential_no_handoff",
                      str(cm.exception))

    def test_brain_refused(self):
        home, m, rid, f = self.waiting_home()
        sess = self.install_sess(
            m, {"tag": "input", "type": "password",
                "autocomplete": ""})
        app._BROWSER_BRAIN_ACTIVE.on = True
        with self.assertRaises(ValueError) as cm:
            app.browser_action("credential_type",
                               value=SECRET)
        self.assertIn("browser_credential_brain_refused",
                      str(cm.exception))
        self.assertEqual(sess.cdp.calls, [])

    def test_empty_and_newline_refused(self):
        home, m, rid, f = self.waiting_home()
        sess = self.install_sess(
            m, {"tag": "input", "type": "password",
                "autocomplete": ""})
        for bad in ("", "a\nb", "a\rb"):
            with self.assertRaises(ValueError):
                app.browser_action("credential_type",
                                   value=bad)
        self.assertEqual(sess.cdp.calls, [])

    def test_forged_row_and_other_home_refused(self):
        home, m, rid, f = self.waiting_home()
        sess = self.install_sess(
            m, {"tag": "input", "type": "password",
                "autocomplete": ""})
        with self.assertRaises(ValueError) as cm:
            app.browser_action(
                "credential_type", value=SECRET,
                delegate_row="forged-row")
        self.assertIn("browser_handoff_not_waiting",
                      str(cm.exception))
        self.assertEqual(sess.cdp.calls, [])
        # explicit correct row works
        out = app.browser_action(
            "credential_type", value=SECRET,
            delegate_row=rid)
        self.assertTrue(out["ok"])

    def test_engine_unavailable_refused_no_fallback(self):
        home, m, rid, f = self.waiting_home()
        sess = self.install_sess(
            m, {"tag": "input", "type": "password",
                "autocomplete": ""})
        app._browser_engine = lambda: "fetch"
        with self.assertRaises(ValueError) as cm:
            app.browser_action("credential_type",
                               value=SECRET)
        self.assertIn("browser_handoff_engine_unavailable",
                      str(cm.exception))
        self.assertEqual(sess.cdp.calls, [])

    def test_status_and_instructions_advertise_door(self):
        home, m, rid, f = self.waiting_home()
        st = app.browser_delegate_status(m)
        self.assertEqual(
            st["card_route"]["credential_entry"]["action"],
            "credential_type")
        self.assertFalse(
            st["card_route"]["credential_entry"]["stored"])
        out = app.browser_action("status")
        self.assertIn("credential door",
                      out["delegate_handoff"]["instructions"])
        self.assertEqual(
            out["card"]["delegate_handoff"]
            ["credential_entry"]["screenshotted"], False)

    def test_devon_type_password_still_engine_refused(self):
        # The door does not weaken the engine: source of the
        # real type action still refuses password fields.
        import inspect
        src = inspect.getsource(app._browser_real)
        self.assertIn("refuses password", src)


if __name__ == "__main__":
    unittest.main()
