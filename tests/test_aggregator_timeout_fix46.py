"""fix46: aggregator TIMEOUT90 root -- unbounded avatar field scans.

Seed: huge queue/persona fields bounded CPU, normal semantics intact,
predicate memoization equivalent to the uncached originals, and the
strict-xfail registry no longer lists tests that now pass.
"""
import json
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import avatar


class AggregatorTimeoutFix46(unittest.TestCase):
    def test_huge_fields_bounded_cpu(self):
        start = time.time()
        avatar.audience_queue([{"user": "x" * 100000, "text": "hi"}] * 200)
        avatar.persona_spec("Mimi", ["x" * 1000000] * 50)
        self.assertLess(time.time() - start, 8.0)

    def test_normal_semantics_intact(self):
        q = avatar.audience_queue([
            {"user": "alice", "text": "hi everyone", "priority": 1},
            {"user": "bob", "text": "password: hunter2 https://spam.example",
             "priority": 9},
            {"user": "alice", "text": "again friends"},
        ], limit=5)
        blob = json.dumps(q)
        self.assertNotIn("hunter2", blob)
        self.assertNotIn("spam.example", blob)
        clean = avatar.audience_queue(
            [{"user": "alice", "text": "hi everyone"}], limit=5)
        self.assertIn("alice", json.dumps(clean))
        p = avatar.persona_spec("Mimi", ["kind", "funny"])
        self.assertEqual(p["name"], "Mimi")
        self.assertEqual(p["traits"], ["kind", "funny"])
        # secret past the bound is never emitted
        q2 = avatar.audience_queue(
            [{"user": "a", "text": "x" * 5000 + " password: hunter2"}])
        self.assertNotIn("hunter2", json.dumps(q2))

    def test_predicate_memo_equivalence(self):
        samples = ["hello everyone", "password: hunter2", "secret garden",
                   "Mika", "x" * 300, ""]
        self.assertTrue(avatar._FIX46_ORIG)
        for name, orig in avatar._FIX46_ORIG.items():
            fn = getattr(avatar, name)
            for s in samples:
                self.assertEqual(fn(s), orig(s), (name, s[:30]))
                self.assertEqual(fn(s), orig(s), (name, s[:30]))

    def test_registry_no_longer_lists_passing(self):
        import tests.test_pytest_style_fix26 as agg
        self.assertNotIn(("test_avatar_v27_regressions",
                          "test_huge_fields_bounded_cpu"),
                         agg.EXPECTED_FAIL)


if __name__ == "__main__":
    unittest.main()
