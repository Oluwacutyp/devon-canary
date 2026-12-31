"""frontier-browser7: needs_confirm folded into checkpoints."""
import json, os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
TOKEN = "tok-1234567890abcdef"


def me(pend=None, sid=None):
    m = {"settings": {"proactive": True,
                      "authority": "delegate"},
         "tasks": [], "reminders": [], "delegate_ledger": [],
         "artifacts": [], "identity": {"name": "A"},
         "facts": [], "chats": [], "chat": [],
         "scope_id": sid if sid is not None
         else app._scope_id_of("owner"),
         "browser": {"cookies": {}, "history": [],
                     "last": {"url":
                              "https://example.com/checkout",
                              "title": "Checkout"}}}
    if pend is not None:
        m["browser"]["card_pending"] = pend
    return m


def pend(**kw):
    p = {"token": TOKEN, "label": "Pay now",
         "url": "https://example.com/pay?secret=xyz",
         "data": "x=1", "exp": time.time() + 300}
    p.update(kw)
    return p


class FakeSess:
    def __init__(self, pending, url="https://shop.example/cart"):
        self.pending = pending
        self.tabs = [{"url": url, "title": "Cart"}]
        self.active = 0


class ConfirmCheckpoint(unittest.TestCase):
    def setUp(self):
        self._fetch = app._browser_fetch_action
        self._real = app._browser_real
        self._load = app.load_home
        self._save = app.save_home
        self._scope_of = app.scope_of
        self._sessions = dict(app._BROWSER_SESSIONS)
        app._BROWSER_SESSIONS.clear()
        self.calls = []

    def tearDown(self):
        app._browser_fetch_action = self._fetch
        app._browser_real = self._real
        app.load_home = self._load
        app.save_home = self._save
        app.scope_of = self._scope_of
        app._BROWSER_SESSIONS.clear()
        app._BROWSER_SESSIONS.update(self._sessions)

    def test_descriptor_fetch_full_token_hidden(self):
        m = me(pend())
        cps = app.browser_checkpoint_descriptors(m)
        self.assertEqual(cps["waiting_confirm"], 1)
        self.assertEqual(cps["waiting"], 1)
        cp = cps["next"]
        self.assertEqual(cp["kind"], "browser_confirm")
        self.assertTrue(cp["id"].startswith("confirm-"))
        self.assertEqual(cp["host"], "example.com")
        self.assertEqual(cp["options"], ["confirm", "cancel"])
        self.assertTrue(cp["token_required"])
        self.assertFalse(cp["token_in_descriptor"])
        self.assertNotIn(TOKEN, json.dumps(cps))
        self.assertNotIn("secret=xyz", json.dumps(cps))
        self.assertTrue(0 < cp["expires_in_seconds"] <= 300)
        self.assertFalse(cps["live"])

    def test_authority_list_next_and_brief(self):
        m = me(pend())
        cps = app.authority_checkpoints(m)
        self.assertEqual(cps["waiting_confirm"], 1)
        self.assertEqual(cps["waiting"], 1)
        self.assertEqual(cps["next"]["kind"], "browser_confirm")
        brief = app.frontier_brief(m)
        self.assertTrue(brief["interrupt"])
        self.assertEqual(
            brief["browser_checkpoints"]["waiting_confirm"], 1)
        self.assertEqual(
            brief["browser_checkpoints"]["next"]["kind"],
            "browser_confirm")
        self.assertEqual(
            brief["authority_checkpoints"]["next"]["kind"],
            "browser_confirm")
        st = app._state_of(m, "owner", True)
        self.assertEqual(
            st["browser_checkpoints"]["waiting_confirm"], 1)
        self.assertNotIn(TOKEN, json.dumps(
            st["browser_checkpoints"]))
        status = app.browser_delegate_status(m)
        self.assertEqual(status["waiting_confirm"], 1)

    def test_forged_and_expired(self):
        for bad in (pend(token="short"), pend(token=123),
                    pend(exp="soon"), pend(exp=True),
                    pend(exp=time.time() + 86400),
                    pend(label=""), "nope"):
            self.assertEqual(
                app.browser_checkpoint_descriptors(
                    me(bad))["rows"], [], bad)
        m = me(pend(exp=time.time() - 5))
        cps = app.browser_checkpoint_descriptors(m)
        self.assertEqual(cps["waiting_confirm"], 0)
        self.assertEqual(cps["expired"], 1)
        self.assertEqual(cps["rows"][0]["options"], ["cancel"])
        self.assertIsNone(cps["next"])
        out = app.authority_decide(
            m, cps["rows"][0]["id"], "confirm", exact=True,
            token=TOKEN, scope="owner")
        self.assertFalse(out["ok"])
        self.assertEqual(out["reason"], "confirmation_expired")

    def test_cdp_session_descriptor_and_foreign_excluded(self):
        m = me()
        app._BROWSER_SESSIONS["owner"] = FakeSess(
            {"token": TOKEN, "label": "Delete account",
             "action": "click", "kw": {},
             "exp": time.time() + 300})
        app._BROWSER_SESSIONS["guest:other"] = FakeSess(
            {"token": "tok-other-123456", "label": "Pay",
             "action": "click", "kw": {},
             "exp": time.time() + 300})
        cps = app.browser_checkpoint_descriptors(m)
        self.assertEqual(cps["waiting_confirm"], 1)
        cp = cps["next"]
        self.assertEqual(cp["engine"], "cdp")
        self.assertEqual(cp["host"], "shop.example")
        self.assertNotIn(TOKEN, json.dumps(cps))

    def test_confirm_token_gate_never_bypassed(self):
        app._browser_fetch_action = lambda *a, **k: \
            self.calls.append((a, k)) or {"ok": True}
        m = me(pend())
        cid = app.browser_checkpoint_descriptors(m)["next"]["id"]
        for tok, reason in (("", "confirm_token_required"),
                            ("wrong-token-123",
                             "confirm_token_mismatch")):
            out = app.authority_decide(
                m, cid, "confirm", exact=True, token=tok,
                scope="owner")
            self.assertFalse(out["ok"])
            self.assertEqual(out["reason"], reason)
            self.assertFalse(out["submitted"])
        self.assertEqual(self.calls, [])
        self.assertIn("card_pending", m["browser"])
        # substring id refused even with the real token
        out = app.authority_decide(
            m, cid[:12], "confirm", exact=True, token=TOKEN,
            scope="owner")
        self.assertFalse(out["ok"])
        self.assertEqual(self.calls, [])

    def test_confirm_exact_executes_fetch_once(self):
        def fake(action, scope, **kw):
            self.calls.append((action, scope, kw))
            return {"ok": True, "engine": "fetch-fallback",
                    "page": {"url": "https://example.com/done",
                             "title": "Done"},
                    "receipt": {"hash": "abc", "prev": "x",
                                "steps": 2}}
        app._browser_fetch_action = fake
        m = me(pend())
        cid = app.browser_checkpoint_descriptors(m)["next"]["id"]
        out = app.authority_decide(
            m, cid, "confirm", exact=True, token=TOKEN,
            scope="owner")
        self.assertTrue(out["ok"], out)
        self.assertTrue(out["submitted"])
        self.assertEqual(out["page_url"],
                         "https://example.com/done")
        self.assertEqual(self.calls,
                         [("confirm", "owner",
                           {"token": TOKEN})])

    def test_confirm_cdp_executes_own_session(self):
        def fake(action, *a, _scope="", **kw):
            self.calls.append((action, _scope, kw))
            return {"ok": True, "engine": "cdp-chrome",
                    "page": {"url": "https://shop.example/ok",
                             "title": "OK"},
                    "receipt": {"hash": "def"}}
        app._browser_real = fake
        m = me()
        app._BROWSER_SESSIONS["owner"] = FakeSess(
            {"token": TOKEN, "label": "Pay",
             "action": "click", "kw": {},
             "exp": time.time() + 300})
        cid = app.browser_checkpoint_descriptors(m)["next"]["id"]
        out = app.authority_decide(
            m, cid, "confirm", exact=True, token=TOKEN,
            scope="owner")
        self.assertTrue(out["ok"], out)
        self.assertEqual(self.calls[0][0], "confirm")
        self.assertEqual(self.calls[0][1], "owner")
        self.assertEqual(self.calls[0][2]["token"], TOKEN)

    def test_cancel_exact_clears_nothing_submitted(self):
        app._browser_fetch_action = lambda *a, **k: \
            self.calls.append((a, k)) or {"ok": True}
        m = me(pend())
        cid = app.browser_checkpoint_descriptors(m)["next"]["id"]
        bad = app.authority_decide(m, cid[:12], "cancel",
                                   exact=True)
        self.assertFalse(bad["ok"])
        self.assertIn("card_pending", m["browser"])
        out = app.authority_decide(m, cid, "cancel", exact=True)
        self.assertTrue(out["ok"])
        self.assertFalse(out["submitted"])
        self.assertNotIn("card_pending", m["browser"])
        self.assertEqual(self.calls, [])
        self.assertEqual(
            app.browser_checkpoint_descriptors(m)["waiting"], 0)

    def test_authority_action_door(self):
        m = me(pend())
        home = {"scopes": {"owner": m}}
        app.load_home = lambda: home
        app.save_home = lambda h: None
        app.scope_of = lambda s, k: ("owner", True)
        cid = app.browser_checkpoint_descriptors(m)["next"]["id"]
        with self.assertRaises(ValueError):
            app.authority_action("confirm", ref=cid, token="")
        self.assertIn("card_pending", m["browser"])
        app._browser_fetch_action = lambda action, scope, **kw: {
            "ok": True, "engine": "fetch-fallback",
            "page": {"url": "https://example.com/done",
                     "title": "Done"}, "receipt": {"hash": "x"}}
        st = app.authority_action("confirm", ref=cid,
                                  token=TOKEN)
        self.assertTrue(st["checkpoint_result"]["ok"])
        self.assertTrue(st["checkpoint_result"]["submitted"])
        self.assertNotIn(TOKEN, json.dumps(
            st["checkpoint_result"]))

    def test_chat_lists_refuses_confirm_cancels(self):
        app._browser_fetch_action = lambda *a, **k: \
            self.calls.append((a, k)) or {"ok": True}
        m = me(pend())
        cid = app.browser_checkpoint_descriptors(m)["next"]["id"]
        text, tool = app.delegate_chat(
            m, "browser checkpoints", "browser checkpoints")
        self.assertIn(cid, text)
        self.assertIn("browser_confirm", text)
        self.assertNotIn(TOKEN, text)
        text, tool = app.delegate_chat(
            m, "confirm checkpoint " + cid,
            "confirm checkpoint " + cid)
        self.assertIn("not confirmed from chat", text)
        self.assertEqual(self.calls, [])
        self.assertIn("card_pending", m["browser"])
        text, tool = app.delegate_chat(
            m, "cancel checkpoint " + cid,
            "cancel checkpoint " + cid)
        self.assertIn("cancelled", text)
        self.assertNotIn("card_pending", m["browser"])

    def test_health_and_shell_token_payload(self):
        st = app.authority_checkpoint_status()
        self.assertTrue(st["includes_browser_confirm"])
        self.assertTrue(st["confirm_token_required"])
        bc = st["browser_checkpoints"]
        self.assertTrue(bc["includes_needs_confirm"])
        self.assertFalse(bc["confirm_token_in_descriptor"])
        page = app._html_bundle()[0]
        self.assertIn("Confirm — do it", page)
        self.assertIn("card.confirm_token", page)
        self.assertIn("browserConfirmToken", page)
        self.assertIn("what_if_confirm", page)


if __name__ == "__main__":
    unittest.main()
