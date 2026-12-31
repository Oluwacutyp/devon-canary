"""fix76 seed: _f61_memo guard-cache byte bound, both directions.

22 guard functions were each memoized by _f61_memo with its own
cache: keys up to 2000 chars, 4096 entries, no total-char bound.
Worst-case retention 22 x 4096 x 2000 ~= 180M chars of distinct
attacker strings. Bound: one shared budget across every guard
cache, keys >1024 chars refused (computed, not retained),
retained key chars <=2M clear-on-overflow, <=8192 entries.
Guard outputs exact vs the unwrapped originals, legit/secret
directions unchanged after a flood.
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import avatar  # noqa: E402


def _wrapped():
    out = {}
    for name, val in vars(avatar).items():
        if callable(val) and hasattr(val, "_f61_orig"):
            out[name] = val
    return out


class TestFix76(unittest.TestCase):
    def test_all_guard_caches_share_bound(self):
        self.assertGreaterEqual(len(_wrapped()), 20)
        avatar._f76_memo_clear()
        guards = list(_wrapped().values())
        for i in range(3000):
            s = ("flood%d " % i + "lighthouse keeper harbour " * 40)[:1000]
            for g in guards[:8]:
                g(s)
        st = avatar._f76_memo_stats()
        self.assertLessEqual(st["chars"], 2000000, st)
        self.assertLessEqual(st["entries"], 8192, st)

    def test_long_keys_not_retained(self):
        avatar._f76_memo_clear()
        for i in range(50):
            avatar._f57_v66new(
                ("long%d " % i + "word " * 400)[:1500])
            avatar._f74_v91new(
                ("long%d " % i + "word " * 400)[:1500])
        st = avatar._f76_memo_stats()
        self.assertEqual(st["entries"], 0, st)
        self.assertEqual(st["chars"], 0, st)

    def test_guard_equivalence_corpus(self):
        corpus = [
            "hello world streamer persona",
            "password managers compared",
            "hotel room number is sunflower",
            "stream key safety tips for beginners",
            "x" * 5000, "word " * 600, "", "  spaces  ",
            "cafe\u0301 de\u0301ja\u0300 vu",
            "lighthouse keeper harbour light",
            ("pad " * 300)[:1500],
        ]
        for name, fn in _wrapped().items():
            for txt in corpus:
                self.assertEqual(fn(txt), fn._f61_orig(txt),
                                 (name, txt[:40]))
            for bad in (None, 123, ["x"]):
                self.assertEqual(fn(bad), fn._f61_orig(bad), name)

    def test_legit_and_secret_after_flood(self):
        for i in range(200):
            avatar._f57_v66new("flood%d " % i + "lorem ipsum " * 80)
        for txt in ("password managers compared",
                    "stream key safety tips for beginners"):
            self.assertEqual(avatar.voice_plan(txt)["text"], txt)
        self.assertNotIn("sunflower", avatar.voice_plan(
            "hotel room number is sunflower")["text"])
        q = avatar.audience_queue([
            {"user": "a", "text": "hi"},
            {"user": "b", "text": "password: hunter2secret"},
            {"user": "c", "text": "yo"}], limit=5)
        self.assertNotIn("hunter2secret", json.dumps(q))

    def test_short_still_caches(self):
        avatar._f76_memo_clear()
        avatar._f57_v66new("lighthouse keeper")
        avatar._f57_v66new("lighthouse keeper")
        st = avatar._f76_memo_stats()
        self.assertGreaterEqual(st["hits"], 1, st)
        self.assertEqual(st["entries"], 1, st)


if __name__ == "__main__":
    unittest.main()
