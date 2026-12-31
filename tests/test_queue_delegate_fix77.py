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
CLEAN = [{"user": u, "text": t} for u, t in zip(USERS, TEXTS)]

class QueueDelegateFix77(unittest.TestCase):
    def q(self, msgs, limit=20):
        r = avatar.audience_queue(msgs, limit=limit)
        return [(x["user"], x["text"]) for x in r["queue"]]

    def test_extra_benign_key_no_collapse(self):
        msgs = CLEAN + [{"user": "zoe", "text": "hello stream",
                         "color": "blue"}]
        self.assertEqual(self.q(msgs),
                         list(zip(USERS, TEXTS))
                         + [("zoe", "hello stream")])

    def test_extra_key_on_every_clean_row(self):
        msgs = [dict(m, color="blue") for m in CLEAN]
        self.assertEqual(self.q(msgs), list(zip(USERS, TEXTS)))

    def test_bad_priority_no_collapse(self):
        for prio in ("high", True, 1.5, [1], {"a": 1}):
            msgs = CLEAN + [{"user": "zoe", "text": "hello stream",
                             "priority": prio}]
            self.assertEqual(self.q(msgs),
                             list(zip(USERS, TEXTS))
                             + [("zoe", "hello stream")], repr(prio))
        msgs = [dict(m, priority="high") for m in CLEAN]
        self.assertEqual(self.q(msgs), list(zip(USERS, TEXTS)))

    def test_secret_extra_still_refused(self):
        for extra in ({"stream_key": "s"}, {"token": "abc"},
                      {"note": "my password is hunter9secret"},
                      {"extra": ["my password is hunter9secret"]}):
            msgs = CLEAN + [dict(user="zoe", text="hello stream",
                                 **extra)]
            with self.assertRaises(ValueError, msg=repr(extra)):
                avatar.audience_queue(msgs, limit=20)

    def test_extra_plus_secret_rows_redacted_not_leaked(self):
        msgs = CLEAN[:8] + [
            {"user": "s%d" % i,
             "text": "my password is hunter%dsecret" % i,
             "color": "blue"} for i in range(8)]
        q = self.q(msgs)
        self.assertEqual(q[:8], list(zip(USERS, TEXTS))[:8])
        self.assertEqual(q[8:], [("[redacted]", "[redacted]")] * 8)
        self.assertNotIn("hunter", str(q))

    def test_dedupe_cap_limit_preserved_with_extras(self):
        msgs = [dict(user="alice", text=t, color="blue")
                for t in TEXTS[:10]]
        self.assertEqual(len(self.q(msgs)), 2)
        msgs = CLEAN + [{"user": "zoe", "text": "hello stream",
                         "color": "blue"}]
        r = avatar.audience_queue(msgs, limit=5)
        self.assertEqual(len(r["queue"]), 5)
        self.assertEqual(r["dropped"], len(msgs) - 5)

if __name__ == "__main__":
    unittest.main()
