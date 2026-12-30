"""fix54 seed: avatar-v58 copy-forward regressions (fix53 neighbours).

v58 copied pre-fix50/51 v57: rig legit exact-only lost both directions
(private-school refused, secret-garden-rose allowed), queue-global
any_bad taint redacted clean neighbours, and queue/persona scans were
unbounded (aggregator huge-fields >100s). Both directions pinned:
exact benign kept / tail + secret refused; clean neighbour kept /
secret + split redacted; huge fields bounded, past-bound never emitted.
"""
import json
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import avatar


class AvatarV58Fix54(unittest.TestCase):
    def test_rig_legit_exact_allowed_tail_refused(self):
        parts = list(avatar.PARTS)
        for name in ("secret-garden.png", "private-school.png"):
            self.assertEqual(
                avatar.rig_plan(name, parts, 100, 100)["image"], name)
        for name in ("secret-garden-rose.png", "private-school-rose.png"):
            with self.assertRaises(ValueError):
                avatar.rig_plan(name, parts, 100, 100)

    def test_queue_clean_neighbour_kept_secret_redacted(self):
        q = avatar.audience_queue(
            [{"user": "a", "text": "hi!", "priority": 1},
             {"user": "b", "text": "password: hunter2", "priority": 9}],
            limit=5)
        self.assertEqual(q["queue"][0]["user"], "a")
        self.assertEqual(q["queue"][0]["text"], "hi!")
        self.assertNotIn("hunter2", json.dumps(q))
        q = avatar.audience_queue(
            [{"user": "alice", "text": "great stream", "priority": 1},
             {"user": "bob", "text": "password: hunter2", "priority": 9}],
            limit=5)
        self.assertIn("alice", [r["user"] for r in q["queue"]])
        self.assertNotIn("hunter2", json.dumps(q))

    def test_queue_split_value_still_redacted(self):
        q = avatar.audience_queue(
            [{"user": "a", "text": "password", "priority": 1},
             {"user": "b", "text": "hunter2", "priority": 1}], limit=5)
        self.assertNotIn("hunter2", json.dumps(q))

    def test_huge_fields_bounded_cpu(self):
        start = time.time()
        avatar.audience_queue([{"user": "x" * 100000, "text": "hi"}] * 200)
        avatar.persona_spec("Mimi", ["x" * 1000000] * 50)
        self.assertLess(time.time() - start, 8.0)
        q = avatar.audience_queue(
            [{"user": "a", "text": "x" * 5000 + " password: hunter2"}])
        self.assertNotIn("hunter2", json.dumps(q))


if __name__ == "__main__":
    unittest.main()
