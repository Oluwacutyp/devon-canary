import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class Personal(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
    def test_identity_supersession_per_user(self):
        a = app.chat("my name is Ada")
        sid = a["state"]["session"]
        self.assertIn("Ada", a["reply"])
        b = app.chat("call me Adaeze", sid)
        self.assertIn("now Adaeze", b["reply"]); self.assertIn("was Ada", b["reply"])
        who = app.chat("who am i", sid)
        self.assertIn("name: Adaeze", who["reply"])
        self.assertIn("Ada → Adaeze", who["reply"])
        other = app.chat("who am i", "judge123")  # guessable: fresh home
        self.assertNotIn("Adaeze", other["reply"])  # contradictory users, no leak
        greet = app.chat("hi", sid)
        self.assertRegex(greet["reply"], r"^(Hey,?|Good (morning|afternoon|evening)) Adaeze")  # fix102 comma greeting copy  # time-aware greeting17 supersedes Hey-only pin
    def test_learned_timezone_not_hardcoded(self):
        sid = app.chat("my timezone is America/Denver")["state"]["session"]
        t = app.chat("what time is it", sid)
        self.assertIn("America/Denver", t["reply"]); self.assertNotIn("WAT", t["reply"])
        bad = app.chat("my timezone is Mars/Olympus", sid)
        self.assertEqual(bad["tool"], "identity.refused")
        fresh = app.chat("what time is it", "guessable-session")
        self.assertIn("UTC", fresh["reply"])
    def test_secret_memory_refused_no_echo(self):
        fake_key = "sk-" + "FAKEtest" * 4
        r = app.chat("remember that my api_key = " + fake_key,
                     "session-sec-123")
        self.assertEqual(r["tool"], "memory.refused-secret")
        self.assertNotIn(fake_key, r["reply"] + str(r["state"]))
    def test_no_session_never_shared_anon(self):
        r1 = app.chat("remember that my dog is Bingo")
        sid = r1["state"]["session"]; self.assertGreaterEqual(len(sid), 8)
        r2 = app.chat("what do you remember about me?")
        self.assertNotIn("Bingo", r2["reply"])  # not the shared anon home
        r3 = app.chat("what do you remember about me?", sid)
        self.assertIn("Bingo", r3["reply"])
    def test_guest_issues_filter_private(self):
        out = app.tool_github("issues", owner=False)
        self.assertNotIn("mock-private", out)
    def test_calc_pow_capped(self):
        with self.assertRaises(Exception): app.tool_calc("9**9**9")
        self.assertIn("= 4", app.tool_calc("2+2"))
    def test_onboarding_asks_when_unknown(self):
        r = app.chat("hi", "guessable-session-fix102")  # fix102 fresh unknown session (shared id polluted by tz test)
        self.assertIn("what's your name", r["reply"])
    def test_secret_not_persisted_in_chat_history(self):
        r = app.chat("remember that api_key=FAKESECRET123456")
        self.assertEqual(r["tool"], "memory.refused-secret")
        sid = r["state"]["session"]
        st = app.personal_state(sid)
        self.assertNotIn("FAKESECRET123456", str(st))
        with open(app.HOME_FILE) as f:
            self.assertNotIn("FAKESECRET123456", f.read())
        r2 = app.chat("remember that my password is hunter2fake", sid)
        self.assertEqual(r2["tool"], "memory.refused-secret")
        self.assertNotIn("hunter2fake", str(app.personal_state(sid)))
    def test_guessable_session_cannot_open_other_home(self):
        a = app.chat("remember that A private fact", "judge123")
        self.assertNotEqual(a["state"]["session"], "judge123")
        b = app.personal_state("judge123")
        self.assertNotIn("A private fact", str(b))
        c = app.personal_state(a["state"]["session"])
        self.assertIn("A private fact", str(c))
if __name__ == "__main__": unittest.main()
