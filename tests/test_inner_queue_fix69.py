import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import avatar

USERS = ["alice","bruno","carla","dario","elena","farid","greta",
         "hassan","ines","jonas","kira","liam"]
TEXTS = ["hello everyone","welcome everyone","great stream tonight",
         "thank you friends","hello friends","welcome friends",
         "thank you everyone","great stream","hello neighbours",
         "welcome neighbours","thank you neighbours",
         "cheerful evening discussion"]
MNEM = ["abandon","ability","able","about","above","absent",
        "absorb","abstract"]
CLEAN = [{"user": u, "text": t} for u, t in zip(USERS, TEXTS)]

class InnerQueueFix69(unittest.TestCase):
    def test_clean_at_pool_plus_secrets_no_corruption(self):
        msgs = CLEAN[:8] + [
            {"user": "s%d" % i,
             "text": "my password is hunter%dsecret" % i}
            for i in range(8)]
        r = avatar.audience_queue(msgs, limit=20)
        q = [(x["user"], x["text"]) for x in r["queue"]]
        self.assertEqual(q[:8], list(zip(USERS, TEXTS))[:8])
        self.assertEqual(q[8:], [("[redacted]", "[redacted]")] * 8)
        self.assertNotIn("hunter", str(r))

    def test_many_secrets_beyond_chunk_no_collapse(self):
        msgs = CLEAN + [
            {"user": "s%d" % i,
             "text": "my password is hunter%dsecret" % i}
            for i in range(12)]
        r = avatar.audience_queue(msgs, limit=20)
        q = [(x["user"], x["text"]) for x in r["queue"]]
        self.assertEqual(q[:12], list(zip(USERS, TEXTS)))
        self.assertEqual(q[12:], [("[redacted]", "[redacted]")] * 8)
        self.assertEqual(len(q), 20)
        self.assertNotIn("hunter", str(r))

    def test_mnemonic_clean_at_or_below_pool_survive(self):
        msgs = CLEAN[:5] + [
            {"user": "m%d" % i, "text": w + " stream"}
            for i, w in enumerate(MNEM)]
        r = avatar.audience_queue(msgs, limit=20)
        q = [(x["user"], x["text"]) for x in r["queue"]]
        self.assertEqual(q[:5], list(zip(USERS, TEXTS))[:5])
        self.assertEqual(q[5:], [("[redacted]", "[redacted]")] * 8)
        for w in MNEM:
            self.assertNotIn(w, str(r))

    def test_user_secret_rows_no_total_collapse(self):
        msgs = CLEAN[:8] + [
            {"user": "my password is hunter%dsecret" % i,
             "text": "hello everyone"} for i in range(8)]
        r = avatar.audience_queue(msgs, limit=20)
        q = [(x["user"], x["text"]) for x in r["queue"]]
        self.assertEqual(q[:8], list(zip(USERS, TEXTS))[:8])
        self.assertEqual(q[8:], [("[redacted]", "[redacted]")] * 8)
        self.assertNotIn("hunter", str(r))

    def test_bad_shape_rows_redacted_count_preserved(self):
        msgs = CLEAN[:8] + ["not a dict", None,
                            {"user": 123, "text": "hi"},
                            {"user": "z", "text": 123}]
        r = avatar.audience_queue(msgs, limit=20)
        q = [(x["user"], x["text"]) for x in r["queue"]]
        self.assertEqual(q[:8], list(zip(USERS, TEXTS))[:8])
        self.assertEqual(q[8:], [("[redacted]", "[redacted]")] * 4)
        with self.assertRaises(ValueError):
            avatar.audience_queue(
                CLEAN + [{"user": "z", "text": "hi",
                          "stream_key": "s"}], limit=20)

    def test_dedupe_cap_limit_empty_preserved(self):
        r = avatar.audience_queue(
            [{"user": "", "text": ""}] * 12, limit=20)
        self.assertEqual(len(r["queue"]), 12)
        msgs = [{"user": "alice", "text": t} for t in TEXTS[:10]]
        r = avatar.audience_queue(msgs, limit=20)
        self.assertEqual(len(r["queue"]), 2)
        msgs = CLEAN[:8] + [
            {"user": "s%d" % i,
             "text": "my password is hunter%dsecret" % i}
            for i in range(8)]
        r = avatar.audience_queue(msgs, limit=5)
        self.assertEqual(len(r["queue"]), 5)
        self.assertEqual(r["dropped"], len(msgs) - 5)

if __name__ == "__main__":
    unittest.main()
