"""fix118: redaction-overreach closures, secret-bearing kept redacted."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app, motion, shape_guard

class RedactionOverreach(unittest.TestCase):
    def test_facet_prose_not_secret(self):
        self.assertFalse(app._facet_secret("credentials are never typed"))
        self.assertFalse(app._facet_secret("credentials"))
        # secret-bearing neighbours still flagged
        self.assertTrue(app._facet_secret("password hunter2secret"))
        self.assertTrue(app._facet_secret("passwordhunter2"))
        self.assertTrue(app._facet_secret("my password is hunter2secret"))

    def test_motion_abstract_prose_keeps(self):
        for raw in ("token is symbolic", "the secret is out",
                    "token is serenity", "password is case-sensitive",
                    "bakingtraywork glows parchment sheets awaiting "
                    "cookie dough rounds"):
            self.assertEqual(motion._clean(raw), raw, raw)

    def test_motion_secret_bearing_redacts(self):
        for raw, bad in (("password is hunter2secret", "hunter2"),
                         ("token is butterfly", "butterfly"),
                         ("my genova parish registry number is "
                          "123456789012", "123456789012")):
            self.assertNotIn(bad, motion._clean(raw), raw)

    def test_memory_recall_owner_value_kept(self):
        r1 = app.chat("remember my walk code is mango42", "fix118-seam")
        r = app.chat("what is my walk code?", r1["state"]["session"])
        self.assertIn("mango42", r["reply"])
        self.assertEqual(r["tool"], "memory.recall")
        # guard still redacts labelled-private outside memory reply
        self.assertNotIn("XUK123456",
                         shape_guard.guard(
                             "my passport number is XUK123456"))
        self.assertNotIn("hunter2value",
                         app.clean_reply("password: hunter2value"))

if __name__ == "__main__":
    unittest.main()
