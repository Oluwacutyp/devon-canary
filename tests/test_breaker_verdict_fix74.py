import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import avatar

USERS = ["alice", "bruno", "carla", "dario", "elena", "farid", "greta",
         "hassan", "ines", "jonas", "kira", "liam"]
TEXTS = ["hello everyone", "welcome everyone", "great stream tonight",
         "thank you friends", "hello friends", "welcome friends",
         "thank you everyone", "great stream", "hello neighbours",
         "welcome neighbours", "thank you neighbours",
         "cheerful evening discussion"]

class BreakerVerdictFix74(unittest.TestCase):
    # Consolidated verdict at fix73 head found avatar-v90/v91
    # wrappers regressed the fix66 queue partition (aggregator
    # 30F+6E, fix66 seed 4/6) and greeting75 reintroduced the
    # quadratic lower sweep. Restore must hold all three.
    def test_queue_partition_survives_v90_v91(self):
        msgs = [{"user": u, "text": t} for u, t in zip(USERS, TEXTS)]
        r = avatar.audience_queue(msgs, limit=20)
        self.assertEqual([(x["user"], x["text"]) for x in r["queue"]],
                         list(zip(USERS, TEXTS)))
        self.assertEqual(r["dropped"], 0)

    def test_secret_sibling_redacted_clean_kept(self):
        msgs = [{"user": u, "text": t} for u, t in zip(USERS, TEXTS)]
        msgs.append({"user": "mallory",
                     "text": "my password is hunter" + "2secret"})
        r = avatar.audience_queue(msgs, limit=20)
        q = [(x["user"], x["text"]) for x in r["queue"]]
        self.assertEqual(q[:12], list(zip(USERS, TEXTS)))
        self.assertEqual(q[12], ("mallory", "[redacted]"))
        self.assertNotIn("hunter" + "2secret", str(r))

    def test_v90_v91_new_family_still_guarded(self):
        # narrow guard: a v91 alive-family token alone is not
        # legit-restored through voice_plan
        tok = sorted(avatar._V91_CONT - avatar._V89_CONT)[0]
        self.assertFalse(avatar._f74_new(tok))
        self.assertEqual(avatar.voice_plan(tok)["text"], tok)

    def test_no_quadratic_lower_sweep(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = open(os.path.join(root, "app.py"), encoding="utf-8").read()
        self.assertNotIn("_nk.lower()==_k.lower()", src)

    def test_snapshot_versions_fresh(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = open(os.path.join(root, "app.py"), encoding="utf-8").read()
        self.assertIn('"version": "%s"' % avatar.VERSION, src)

    def test_norm_joins_bounded_cache(self):
        self.assertIs(avatar._v91_norm, avatar._f71_norm)
        self.assertIs(avatar._v92_norm, avatar._f71_norm)
        self.assertIs(avatar._v90_norm, avatar._f71_norm)

if __name__ == "__main__":
    unittest.main()
