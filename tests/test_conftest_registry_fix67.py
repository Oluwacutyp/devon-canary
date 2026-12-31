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

class ConftestRegistryFix67(unittest.TestCase):
    def test_registry_exact_no_xpass_no_unregistered(self):
        # Registry disposition pin: 12 files, 62 strict-xfail ids (fix78 isolate: rehearsal local-pass XPASS removed),
        # each reason names superseding surface; doors skip named.
        sys.path.insert(0, os.path.join(
            os.path.dirname(os.path.abspath(__file__))))
        import conftest
        self.assertEqual(len(conftest.RESIDUALS), 12)
        self.assertEqual(
            sum(len(v) for v in conftest.RESIDUALS.values()), 62)
        self.assertEqual(set(conftest.RESIDUALS),
                         set(conftest.REASONS))
        for fname, ids in conftest.RESIDUALS.items():
            self.assertTrue(all(i.startswith("tests/" + fname + "::")
                                for i in ids), fname)
            self.assertIn("superseded", conftest.REASONS[fname])

    def test_mnemonic_beyond_pool_clean_neighbours_survive(self):
        msgs = [{"user": u, "text": t}
                for u, t in zip(USERS, TEXTS)]
        msgs += [{"user": "m%d" % i, "text": w + " stream"}
                 for i, w in enumerate(MNEM)]
        r = avatar.audience_queue(msgs, limit=20)
        q = [(x["user"], x["text"]) for x in r["queue"]]
        self.assertEqual(q[:12], list(zip(USERS, TEXTS)))
        self.assertEqual(q[12:], [("[redacted]", "[redacted]")] * 8)
        for w in MNEM:
            self.assertNotIn(w, str(r))

    def test_split_label_beyond_pool_no_collapse_no_leak(self):
        msgs = [{"user": u, "text": t}
                for u, t in zip(USERS, TEXTS)]
        msgs.append({"user": "password", "text": "hunter2secret"})
        r = avatar.audience_queue(msgs, limit=20)
        q = [(x["user"], x["text"]) for x in r["queue"]]
        self.assertEqual(len(q), 13)
        self.assertEqual([u for u, _ in q], USERS + ["password"])
        self.assertTrue(all(t == "[redacted]" for _, t in q))
        self.assertNotIn("hunter2secret", str(r))

    def test_split_text_label_beyond_pool_no_collapse(self):
        msgs = [{"user": u, "text": t}
                for u, t in zip(USERS, TEXTS)]
        msgs += [{"user": "mallory", "text": "password"},
                 {"user": "mallory2", "text": "hunter2secret"}]
        r = avatar.audience_queue(msgs, limit=20)
        q = [(x["user"], x["text"]) for x in r["queue"]]
        self.assertEqual(len(q), 14)
        self.assertTrue(all(t == "[redacted]" for _, t in q))
        self.assertNotIn("hunter2secret", str(r))
        self.assertEqual([u for u, _ in q[:12]], USERS)

    def test_clean_looking_split_value_not_leaked(self):
        # Value is a legit-looking word split from its label:
        # taint-all must still redact every text beyond pool.
        msgs = [{"user": u, "text": t}
                for u, t in zip(USERS, TEXTS)]
        msgs += [{"user": "mallory", "text": "password"},
                 {"user": "mallory2", "text": "sunshine"}]
        r = avatar.audience_queue(msgs, limit=20)
        self.assertTrue(all(x["text"] == "[redacted]"
                            for x in r["queue"]))
        self.assertEqual(len(r["queue"]), 14)

    def test_mnemonic_dedupe_cap_limit_preserved(self):
        msgs = [{"user": u, "text": t}
                for u, t in zip(USERS, TEXTS)]
        msgs += [{"user": "m%d" % i, "text": w + " stream"}
                 for i, w in enumerate(MNEM)]
        r = avatar.audience_queue(msgs, limit=5)
        self.assertEqual(len(r["queue"]), 5)
        self.assertEqual(r["dropped"], len(msgs) - 5)

if __name__ == "__main__":
    unittest.main()
