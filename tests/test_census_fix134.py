import os, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DEVON_MOCK", "1")
os.environ.setdefault("DEVON_HOME",
                      tempfile.mktemp(suffix="-fix134.json"))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: E402

# fix134: registry 38 next cluster (Merlin hardest).
# Onboarding organ claimed onboarding_v1 but absent:
# start/stop fallback, no empty_state/onboarding
# surface, compound identity one field, junk identity
# leak, send-email article gap, please-confirm blocked,
# thanks/whats-next/help-prefix missing. 12 demo_polish
# ids close; UI/a11y shell markers stay registered
# (shell high-radius). Registry 38 -> 26 ids, 7 files.

class Fix134(unittest.TestCase):
    def test_registry_26_after_onboarding(self):
        self.assertEqual(len(conftest.RESIDUALS), 7)
        ids = [i for v in conftest.RESIDUALS.values()
               for i in v]
        self.assertEqual(len(ids), 26)
        self.assertEqual(
            conftest.RESIDUALS["test_demo_polish.py"],
            ["tests/test_demo_polish.py::DemoPolish::"
             "test_ui_empty_and_retry_surface"])

    def test_onboarding_flow_and_surface(self):
        import app
        if os.path.exists(app.HOME_FILE):
            os.remove(app.HOME_FILE)
        d = app.chat("hi")
        sid = d["state"]["session"]
        self.assertIn("start onboarding", d["reply"])
        self.assertIn("Guest home", d["reply"])
        st = app.personal_state(sid)
        self.assertEqual(st["onboarding"]["next_field"],
                         "name")
        self.assertIn("start onboarding",
                      st["suggestions"])
        self.assertTrue(app.personal_state()
                        ["empty_state"]["is_new_home"])
        d = app.chat("start onboarding", sid)
        self.assertEqual(d["tool"], "onboarding.start")
        d = app.chat("wallet", sid)
        self.assertNotEqual(
            d["state"]["identity"].get("name"), "wallet")
        d = app.chat("Adaeze", sid)
        self.assertEqual(d["tool"], "onboarding.answer")
        self.assertEqual(d["state"]["identity"]["name"],
                         "Adaeze")
        app.chat("Lagos", sid)
        d = app.chat("Not/AZone", sid)
        self.assertEqual(d["tool"], "onboarding.retry")
        app.chat("Africa/Lagos", sid)
        d = app.chat("skip", sid)
        self.assertEqual(d["tool"], "onboarding.skip")
        app.chat("she/her", sid)
        d = app.chat("NGN", sid)
        self.assertTrue(d["state"]["onboarding"]
                        ["complete"])

    def test_compound_and_unscripted(self):
        import app
        if os.path.exists(app.HOME_FILE):
            os.remove(app.HOME_FILE)
        sid = app.chat("hi")["state"]["session"]
        d = app.chat("my name is Adaeze, i live in Lagos, "
                     "my timezone is Africa/Lagos", sid)
        self.assertEqual(d["tool"], "identity.learn-multi")
        self.assertEqual(d["state"]["onboarding"]
                         ["progress"], "3/6")
        self.assertEqual(app.chat("thanks", sid)["tool"],
                         "social.ack")
        self.assertEqual(app.chat("what's next", sid)
                         ["tool"], "next_move")
        self.assertEqual(
            app.chat("send email saying hi", sid)["tool"],
            "write.refused-named")
        app.chat("never comment without asking", sid)
        self.assertNotEqual(
            app.chat("please confirm comment on the PR",
                     sid)["tool"], "rules.blocked")

    def test_sanitize_and_junk_identity(self):
        import app, json, time
        me = app._blank()
        me["onboard_pending"] = "password is hunter2secret"
        me["onboard_skipped"] = ["name", "evil", 42]
        me = app._sanitize_me(me, "guest:x")
        self.assertEqual(me["onboard_pending"], "")
        self.assertEqual(me["onboard_skipped"], ["name"])
        me["onboard_pending"] = "name"
        me["onboard_pending_at"] = int(time.time()) - 7200
        self.assertEqual(app._sanitize_me(me, "guest:x")
                         ["onboard_pending"], "")

if __name__ == "__main__":
    unittest.main()
