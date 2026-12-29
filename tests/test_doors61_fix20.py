import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app


class Doors61Fix20(unittest.TestCase):
    def test_redact_second_pass_cached_and_identity(self):
        me = app._blank()
        me["chat"] = [{"you": "payout acme %d" % i,
                       "devon": "reply %d" % i} for i in range(200)]
        me["identity"] = {"name": "Ada"}
        app._redact_me_secrets(me)
        chat_before = me["chat"]
        calls = []
        orig = app._safe_text
        app._safe_text = lambda t: (calls.append(t), orig(t))[1]
        try:
            app._redact_me_secrets(me)
        finally:
            app._safe_text = orig
        # Unchanged strings are memo hits: no re-scan, same objects.
        self.assertEqual(calls, [])
        self.assertIs(me["chat"], chat_before)

    def test_redact_still_redacts_new_secret(self):
        me = app._blank()
        key = "cron-key-abcdef0123456789"
        me["notes"] = [{"text": "see " + key}]
        app._redact_me_secrets(me)
        self.assertNotIn(key, str(me["notes"]))
        self.assertIn("[redacted]", str(me["notes"]))

    def test_facet_canonical_memo_consistent(self):
        for _ in range(3):
            self.assertTrue(app._facet_canonical("epigraphy hieratic"))
            self.assertFalse(app._facet_canonical("payout acme 100"))
            self.assertTrue(app._facet_canonical("metacarpal 7.5cm"))

    def test_guard_token_memo_consistent(self):
        ws = frozenset({"acme", "emolument"})
        for _ in range(3):
            self.assertTrue(app._guard(r"(?:please )?", ws, "please acme"))
            self.assertFalse(app._guard(r"(?:please )?", ws, "please other"))
            self.assertTrue(app._alt_any(ws, "x emolument y"))
            self.assertFalse(app._alt_any(ws, "x other y"))


if __name__ == "__main__":
    unittest.main()
