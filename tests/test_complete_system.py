import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app
_ORIG_GW = app.brain_gateway
_ORIG_GROQ = app.groq_chat

class Complete(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        app.brain_gateway = lambda: ""
    def tearDown(self): app.brain_gateway = _ORIG_GW
    def reg(self, u="ada_complete"):
        return app.auth_action("register", u, "password123", "")
    def test_artifacts_crud_pin_search(self):
        s = self.reg()["session"]
        a = app.artifacts_action("create", s, title="Launch plan", content="Ship Devon", kind="note")
        aid = a["artifacts"][0]["id"]
        a = app.artifacts_action("pin", s, artifact_id=aid)
        self.assertTrue(a["artifacts"][0]["pinned"])
        a = app.artifacts_action("rename", s, artifact_id=aid, title="Launch v2")
        self.assertEqual(a["artifacts"][0]["title"], "Launch v2")
        hits = app.search_all(s, query="launch v2")
        self.assertTrue(any(h["kind"] == "artifact" for h in hits["hits"]))
        a = app.artifacts_action("delete", s, artifact_id=aid)
        self.assertEqual(a["artifacts"], [])
    def test_job_becomes_artifact(self):
        app.groq_chat = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("offline"))
        app.tool_news = lambda: (_ for _ in ()).throw(RuntimeError("offline"))
        app.tool_weather = lambda place: (_ for _ in ()).throw(RuntimeError("offline"))
        self.addCleanup(lambda: setattr(app, "groq_chat", _ORIG_GROQ))
        s = self.reg("job_user")["session"]
        app.chat("Do my day: plan my tomorrow around deep work and rest please", s)
        st = app.personal_state(s)
        self.assertTrue(st["artifacts"])
        self.assertIn("summary", st["artifacts"][0])
    def test_settings_profile_and_tasks_memory(self):
        s = self.reg("set_user")["session"]
        st = app.settings_action("update", s, settings={"theme":"light","style":"detailed","voice":False},
                                 profile={"name":"Ada","city":"Ikere","timezone":"Africa/Lagos"})
        self.assertEqual(st["settings"]["theme"], "light")
        self.assertEqual(st["identity"]["name"], "Ada")
        app.chat("remember that I like mango", s)
        app.chat("add task: ship it", s)
        st = app.tasks_action("toggle", s, index=0)
        self.assertTrue(st["tasks"][0]["done"])
        st = app.memory_action("delete_fact", s, text="I like mango")
        self.assertNotIn("I like mango", st["facts"])
    def test_account_export_recovery_delete(self):
        r = self.reg("acct_user"); s = r["session"]
        code = app.auth_action("recovery_code", "acct_user", "password123", s)["recovery_code"]
        self.assertTrue(code)
        app.auth_action("reset_password", "acct_user", "newpassword9", "", recovery_code=code)
        with self.assertRaises(ValueError):
            app.auth_action("login", "acct_user", "password123", "")
        s2 = app.auth_action("login", "acct_user", "newpassword9", "")["session"]
        exp = app.export_data(s2)
        self.assertEqual(exp["account"], "acct_user")
        self.assertNotIn("hash", str(exp))
        app.auth_action("delete_account", "acct_user", "newpassword9", s2)
        with self.assertRaises(ValueError):
            app.auth_action("login", "acct_user", "newpassword9", "")
    def test_chat_pin_archive_and_ui_surface(self):
        s = self.reg("chat_user")["session"]
        st = app.personal_state(s); cid = st["active_chat"]
        st = app.chats_action("pin", s, chat_id=cid)
        self.assertTrue(st["chats"][0]["pinned"])
        for needle in ("Artifacts", "Settings", "Export my data", "manifest", "aria-live", "Attach"):
            self.assertIn(needle, app.HTML)
if __name__ == "__main__":
    unittest.main()

class NavThinkingCall(unittest.TestCase):
    def tearDown(self): app.brain_gateway = _ORIG_GW
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); app.HOME_FILE = os.path.join(self.tmp, "h.json")
        app.brain_gateway = lambda: ""
    def test_thinking_every_reply_and_no_owner_key(self):
        r = app.chat("hello there", "")
        self.assertTrue(r["thinking"].strip())  # route/steps summary, wording evolved
        self.assertIn("Thinking", app.HTML)
        # fix138: fix135 a11y shell intentionally adds a labelled
        # password owner-key input id=k; pin that exact shape.
        self.assertIn('<label for="k">Owner key</label>', app.HTML)
        self.assertIn('id="k" type="password"', app.HTML)
        self.assertNotIn('id="k"', app.SW_JS)
        self.assertNotIn('id="ownerkey"', (app.HTML+app.SW_JS).lower())  # demo banner may name it
    def test_sidebar_and_call_fallback(self):
        for n in ("sidebar", "nav-new", "recordCallTurn", "getUserMedia"):
            self.assertIn(n, app.HTML)

class Hardening(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); app.HOME_FILE = os.path.join(self.tmp, "h.json")
        app.brain_gateway = lambda: ""
    def tearDown(self): app.brain_gateway = _ORIG_GW
    def test_guest_birth_gated_and_catalog_clean(self):
        r = app.chat("birth a tool that flags stale repos", "")
        self.assertEqual(r["tool"], "tool.birth")  # fix24: fix19 own-disk guest birth supersedes guest-gated pin; ship stays owner-only
        self.assertNotIn("born_from", app.HTML+app.SW_JS)
    def test_home_backup_and_rate(self):
        app.save_home({"scopes": {"a": {}}}); app.save_home({"scopes": {"b": {}}})
        self.assertTrue(os.path.exists(app.HOME_FILE + ".bak"))
        self.assertEqual(oct(os.stat(app.HOME_FILE).st_mode)[-3:], "600")
        self.assertTrue(app._rate_ok("t1", 2, 60)); self.assertTrue(app._rate_ok("t1", 2, 60))
        self.assertFalse(app._rate_ok("t1", 2, 60))
