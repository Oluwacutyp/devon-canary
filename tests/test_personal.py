import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class Personal(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
    def test_identity_supersession_per_user(self):
        a = app.chat("my name is Ada", "session-ada-123")
        self.assertIn("Ada", a["reply"])
        b = app.chat("call me Adaeze", "session-ada-123")
        self.assertIn("now Adaeze", b["reply"]); self.assertIn("was Ada", b["reply"])
        who = app.chat("who am i", "session-ada-123")
        self.assertIn("name: Adaeze", who["reply"])
        self.assertIn("Ada → Adaeze", who["reply"])
        other = app.chat("who am i", "session-bello-456")
        self.assertNotIn("Adaeze", other["reply"])  # contradictory users, no leak
        greet = app.chat("hi", "session-ada-123")
        self.assertIn("Hey Adaeze", greet["reply"])
    def test_learned_timezone_not_hardcoded(self):
        app.chat("my timezone is America/Denver", "session-tz-1234")
        t = app.chat("what time is it", "session-tz-1234")
        self.assertIn("America/Denver", t["reply"]); self.assertNotIn("WAT", t["reply"])
        bad = app.chat("my timezone is Mars/Olympus", "session-tz-1234")
        self.assertEqual(bad["tool"], "identity.refused")
        fresh = app.chat("what time is it", "session-new-9999")
        self.assertIn("UTC", fresh["reply"])
    def test_secret_memory_refused_no_echo(self):
        r = app.chat("remember that my api_key = sk-12345678901234567890abcd",
                     "session-sec-123")
        self.assertEqual(r["tool"], "memory.refused-secret")
        self.assertNotIn("sk-1234", r["reply"] + str(r["state"]))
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
        r = app.chat("hi", "session-fresh-77")
        self.assertIn("what's your name", r["reply"])
if __name__ == "__main__": unittest.main()
