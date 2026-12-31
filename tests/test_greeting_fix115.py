import os, unittest
os.environ.setdefault("DEVON_MOCK", "1")
import app

def T(q, tz="Africa/Lagos"):
    o = app.chat(q, tz=tz)
    return o.get("tool"), o["reply"]

class GreetingFix115(unittest.TestCase):
    def test_own_time_phrases(self):
        for q in ("tell me the current time", "tell me current time",
                  "what is the current time", "home time",
                  "home timezone", "what is home time", "time rn"):
            tool, reply = T(q)
            self.assertEqual(tool, "time", q)
            self.assertIn("Africa/Lagos", reply, q)
            self.assertNotIn("don't recognise", reply, q)
    def test_time_rn_route(self):
        self.assertIsNotNone(app._TIME_RE.fullmatch("time rn"))
    def test_please_now_suffix(self):
        for q, want in (("time in lagos please now", "Africa/Lagos"),
                        ("time in sydney please now", "Australia/Sydney"),
                        ("lagos time please now", "Africa/Lagos"),
                        ("please time in lagos now", "Africa/Lagos")):
            tool, reply = T(q, tz="America/Phoenix")
            self.assertEqual(tool, "time", q)
            self.assertIn(want, reply, q)
            self.assertNotIn("don't recognise", reply, q)
    def test_please_now_ambiguous_bare(self):
        for q in ("time in hobart please now",
                  "time in santo domingo please now",
                  "santa fe time please now"):
            tool, reply = T(q)
            self.assertEqual(tool, "time", q)
            self.assertIn("ambiguous", reply, q)
    def test_please_junk_stripped(self):
        tool, reply = T("time in lagos please")
        self.assertIn("Africa/Lagos", reply)
        self.assertNotIn("don't recognise that place", reply)
    def test_refuse_and_unknown_untouched(self):
        tool, reply = T("time in lagos, ghana please now")
        self.assertTrue("ambiguous" in reply
                        or "don't recognise" in reply, reply)
        self.assertFalse(app._TIME_RE.fullmatch("time in lagos elections"))
        tool, reply = T("current time complexity")
        self.assertNotIn("Africa/Lagos.", reply)
    def test_qualified_unchanged(self):
        tool, reply = T("time in hobart tasmania please now")
        self.assertIn("Australia/Hobart", reply)
        tool, reply = T("tell me the current time in sydney")
        self.assertIn("Australia/Sydney", reply)

if __name__ == "__main__":
    unittest.main()
