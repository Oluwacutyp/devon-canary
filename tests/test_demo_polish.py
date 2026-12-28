import json, os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class DemoPolish(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
    def guest(self):
        d = app.chat("hi")
        return d["state"]["session"], d
    def test_new_home_empty_state_and_suggestions(self):
        sid, d = self.guest()
        st = app.personal_state(sid)
        self.assertFalse(st["empty_state"]["is_new_home"])  # chat stored
        self.assertTrue(app.personal_state()["empty_state"]["is_new_home"])
        self.assertIn("identity", st["empty_state"]["empty"])
        self.assertEqual(st["onboarding"]["next_field"], "name")
        self.assertEqual(st["onboarding"]["scope"], "guest")
        self.assertIn("start onboarding", st["suggestions"])
        self.assertIn("start onboarding", d["reply"])
        self.assertIn("Guest home", d["reply"])
    def test_onboarding_flow_bare_answers_skip_complete(self):
        sid, _ = self.guest()
        d = app.chat("start onboarding", sid)
        self.assertEqual(d["tool"], "onboarding.start")
        self.assertIn("What should I call you?", d["reply"])
        d = app.chat("Adaeze", sid)
        self.assertEqual(d["tool"], "onboarding.answer")
        self.assertEqual(d["state"]["identity"]["name"], "Adaeze")
        self.assertIn("Which city", d["reply"])
        d = app.chat("Lagos", sid)
        self.assertIn("timezone", d["reply"].lower())
        d = app.chat("Not/AZone", sid)
        self.assertEqual(d["tool"], "onboarding.retry")
        self.assertNotIn("timezone", d["state"]["identity"])
        d = app.chat("Africa/Lagos", sid)
        self.assertEqual(d["state"]["identity"]["timezone"], "Africa/Lagos")
        d = app.chat("skip", sid)  # language
        self.assertEqual(d["tool"], "onboarding.skip")
        self.assertIn("language", d["state"]["onboarding"]["skipped"])
        app.chat("she/her", sid)
        d = app.chat("NGN", sid)
        self.assertTrue(d["state"]["onboarding"]["complete"])
        self.assertIn("complete", d["reply"])
    def test_onboarding_command_not_hijacked_and_stop(self):
        sid, _ = self.guest()
        app.chat("start onboarding", sid)
        d = app.chat("brief me", sid)
        self.assertEqual(d["tool"], "briefing")
        self.assertNotIn("name", d["state"]["identity"])
        d = app.chat("stop onboarding", sid)
        self.assertEqual(d["tool"], "onboarding.stop")
        d = app.chat("Adaeze", sid)
        self.assertNotIn("name", d["state"]["identity"])
    def test_onboarding_secret_and_question_not_stored(self):
        sid, _ = self.guest()
        app.chat("start onboarding", sid)
        d = app.chat("password is hunter2secret", sid)
        self.assertEqual(d["tool"], "memory.refused-secret")
        self.assertNotIn("hunter2secret", json.dumps(d["state"]))
        d = app.chat("why do you ask?", sid)
        self.assertNotIn("name", d["state"]["identity"])
    def test_compound_identity_one_sentence(self):
        sid, _ = self.guest()
        d = app.chat("my name is Adaeze, i live in Lagos, "
                     "my timezone is Africa/Lagos", sid)
        self.assertEqual(d["tool"], "identity.learn-multi")
        self.assertEqual(d["state"]["identity"]["name"], "Adaeze")
        self.assertEqual(d["state"]["identity"]["city"], "Lagos")
        self.assertEqual(d["state"]["identity"]["timezone"],
                         "Africa/Lagos")
        self.assertEqual(d["state"]["onboarding"]["progress"], "3/6")
    def test_unscripted_prefixes_and_social(self):
        sid, _ = self.guest()
        self.assertEqual(app.chat("hey devon, brief me please", sid)
                         ["tool"], "briefing")
        self.assertEqual(app.chat("yo devon pls help", sid)["tool"],
                         "help")
        d = app.chat("thanks", sid)
        self.assertEqual(d["tool"], "social.ack")
        self.assertIn("Next move", d["reply"])
        d = app.chat("what's next", sid)
        self.assertEqual(d["tool"], "next_move")
        d = app.chat("asdf qwer zxcv", sid)
        self.assertEqual(d["tool"], "fallback")
        self.assertIn("nothing was executed or stored", d["reply"])
        self.assertIn("start onboarding", d["reply"])
    def test_owner_onboarding_scope_named_no_leak(self):
        if not app.OWNER_KEY:
            self.skipTest("owner key not configured in test env")
        d = app.chat("start onboarding", "", app.OWNER_KEY)
        self.assertEqual(d["state"]["scope"], "owner")
        self.assertIn("Owner home", d["reply"])
        sid, g = self.guest()
        self.assertEqual(g["state"]["identity"], {})
    def test_forget_everything_resets_onboarding(self):
        sid, _ = self.guest()
        app.chat("start onboarding", sid); app.chat("Adaeze", sid)
        app.chat("forget everything about me", sid)
        st = app.personal_state(sid)
        self.assertEqual(st["identity"], {})
        self.assertEqual(st["onboarding"]["pending"], "")
        self.assertEqual(st["onboarding"]["progress"], "0/6")
    def test_junk_onboarding_state_sanitized(self):
        me = app._blank()
        me["onboard_pending"] = "password is hunter2secret"
        me["onboard_skipped"] = ["name", "evil", 42]
        me = app._sanitize_me(me, "guest:x")
        self.assertEqual(me["onboard_pending"], "")
        self.assertEqual(me["onboard_skipped"], ["name"])
        self.assertNotIn("hunter2secret",
                         json.dumps(app._onboarding_surface(me)))
    def test_pending_expires_no_stale_hijack(self):
        import time as _t
        me = app._blank(); me["onboard_pending"] = "name"
        me["onboard_pending_at"] = int(_t.time()) - 7200
        me = app._sanitize_me(me, "guest:x")
        self.assertEqual(me["onboard_pending"], "")
        me["onboard_pending"] = "name"
        me["onboard_pending_at"] = int(_t.time())
        me = app._sanitize_me(me, "guest:x")
        self.assertEqual(me["onboard_pending"], "name")
    def test_breaker_stale_pending_and_skipped(self):
        sid, _ = self.guest()
        app.chat("start onboarding", sid)
        app.chat("my name is Adaeze", sid)
        d = app.chat("Lagos", sid)
        self.assertEqual(d["state"]["identity"]["name"], "Adaeze")
        self.assertEqual(d["state"]["identity"]["city"], "Lagos")
        sid2, _ = self.guest()
        app.chat("start onboarding", sid2); app.chat("skip", sid2)
        app.chat("my name is Grace", sid2)
        app.chat("forget my name", sid2)
        d = app.chat("start onboarding", sid2)
        self.assertIn("call you", d["reply"])
    def test_breaker_pending_no_hijack(self):
        for cmd in ("wallet", "repos", "tasks", "notes", "rules",
                    "email bob", "merge it", "buy milk",
                    "don't comment without asking", "ask before paying",
                    "build a tool that flags stale repos",
                    "call me Adaeze", "hi", "skip.", "later",
                    "thanks a lot", "done 1", "claim"):
            sid, _ = self.guest()
            app.chat("start onboarding", sid)
            d = app.chat(cmd, sid)
            self.assertNotEqual(d["state"]["identity"].get("name"),
                                cmd, cmd)
    def test_breaker_compound_no_preempt(self):
        sid, _ = self.guest()
        d = app.chat("note: my name is Adaeze, i live in Lagos", sid)
        self.assertEqual(d["tool"], "notes.write")
        self.assertNotIn("name", d["state"]["identity"])
        d = app.chat("send email saying my name is Adaeze, "
                     "i live in Lagos", sid)
        self.assertEqual(d["tool"], "write.refused-named")
        d = app.chat("what if my name is Adaeze, i live in Lagos?", sid)
        self.assertNotIn("name", d["state"]["identity"])
        d = app.chat("my sister said my name is Adaeze and "
                     "i live in Lagos", sid)
        self.assertNotIn("name", d["state"]["identity"])
    def test_breaker_normalization_content(self):
        sid, _ = self.guest()
        d = app.chat("remember that I said please", sid)
        self.assertIn("I said please", d["reply"])
        d = app.chat("my name is Please", sid)
        self.assertEqual(d["state"]["identity"]["name"], "Please")
        app.chat("never comment without asking", sid)
        d = app.chat("please confirm comment on the PR", sid)
        self.assertNotEqual(d["tool"], "rules.blocked")
        sid2, _ = self.guest()
        self.assertEqual(app.chat("can you please send email to bob",
                                  sid2)["tool"], "write.refused-named")
        app.chat("start onboarding", sid2)
        d = app.chat("Devon Jr", sid2)
        self.assertEqual(d["state"]["identity"]["name"], "Devon Jr")
    def test_breaker_junk_identity_and_idempotent_retry(self):
        sid, _ = self.guest()
        home = app.load_home()
        scope = [k for k in home["scopes"]
                 if k.startswith("guest:")][-1]
        home["scopes"][scope]["identity"] = {
            "name": "password is hunter2secret", "evil": "x"}
        app.save_home(home)
        d = app.chat("who am i", sid)
        self.assertNotIn("hunter2secret", d["reply"])
        self.assertNotIn("evil", d["reply"])
        sid2, _ = self.guest()
        a = app.chat("add task: ship it", sid2, op_id="op-test-1234")
        b = app.chat("add task: ship it", sid2, op_id="op-test-1234")
        self.assertTrue(b.get("replayed"))
        self.assertEqual(len(b["state"]["tasks"]), 1)
        self.assertEqual(a["reply"], b["reply"])
    def test_ui_empty_and_retry_surface(self):
        self.assertIn("Getting set up", app.HTML)
        self.assertIn("renderChips", app.HTML)
        self.assertIn("AbortController", app.HTML)
        self.assertIn("aria-live", app.HTML)
        self.assertIn("New home", app.HTML)

if __name__ == "__main__":
    unittest.main()
