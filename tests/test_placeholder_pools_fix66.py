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

class PlaceholderPoolsFix66(unittest.TestCase):
    def test_nine_plus_distinct_legit_texts_survive(self):
        msgs = [{"user": u, "text": t} for u, t in zip(USERS, TEXTS)]
        r = avatar.audience_queue(msgs, limit=20)
        self.assertEqual([(x["user"], x["text"]) for x in r["queue"]],
                         list(zip(USERS, TEXTS)))
        self.assertEqual(r["dropped"], 0)

    def test_secret_sibling_does_not_collapse_clean_neighbours(self):
        msgs = [{"user": u, "text": t} for u, t in zip(USERS, TEXTS)]
        msgs.append({"user": "mallory",
                     "text": "my password is hunter2secret"})
        r = avatar.audience_queue(msgs, limit=20)
        q = [(x["user"], x["text"]) for x in r["queue"]]
        self.assertEqual(q[:12], list(zip(USERS, TEXTS)))
        self.assertEqual(q[12], ("mallory", "[redacted]"))
        self.assertNotIn("hunter2secret", str(r))

    def test_pool_phrase_texts_not_swapped(self):
        pool = ["credential evaluation office hours",
                "vault gymnastics stream", "padlock sport",
                "design history workshop", "stream night",
                "welcome everyone", "cheerful", "zelda"]
        texts = pool + TEXTS[:4]
        msgs = [{"user": u, "text": t}
                for u, t in zip(USERS, texts)]
        r = avatar.audience_queue(msgs, limit=20)
        self.assertEqual([x["text"] for x in r["queue"]], texts)

    def test_distinct_users_beyond_pool_survive(self):
        msgs = [{"user": u, "text": "great stream"} for u in USERS]
        r = avatar.audience_queue(msgs, limit=20)
        self.assertEqual([x["user"] for x in r["queue"]], USERS)

    def test_dedupe_cap_limit_preserved_beyond_pool(self):
        msgs = [{"user": "alice", "text": t} for t in TEXTS[:10]]
        r = avatar.audience_queue(msgs, limit=20)
        # per-user cap 2 still applies
        self.assertEqual(len(r["queue"]), 2)
        msgs = [{"user": u, "text": t}
                for u, t in zip(USERS, TEXTS)]
        msgs.append(dict(msgs[0]))
        r = avatar.audience_queue(msgs, limit=5)
        self.assertEqual(len(r["queue"]), 5)
        self.assertEqual(r["dropped"], len(msgs) - 5)

    def test_split_label_value_still_redacted(self):
        msgs = [{"user": u, "text": "great stream"}
                for u in USERS]
        msgs.append({"user": "password", "text": "hunter2secret"})
        r = avatar.audience_queue(msgs, limit=20)
        self.assertNotIn("hunter2secret", str(r))
        self.assertTrue(any(x["text"] == "[redacted]"
                            for x in r["queue"]))

if __name__ == "__main__":
    unittest.main()
