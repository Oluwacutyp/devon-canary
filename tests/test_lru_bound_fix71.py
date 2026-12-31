"""fix71 seed: lru norm-chain byte bound, both directions.

56 avatar generations each lru_cache(maxsize=4096) the same norm
function; one long text was retained as a key in every cache and
key length was unbounded (4096 x payload-size retained).
Bound: long keys refused, retained key chars byte-bounded across
the unique caches, outputs exact legit/secret/non-str.
"""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import avatar  # noqa: E402


def _norm_caches():
    out = {}
    for name, val in vars(avatar).items():
        if re.fullmatch(r"_v\d+_norm_cached", name):
            out[name] = val
    return out


def _unique_caches():
    seen = {}
    for name, fn in _norm_caches().items():
        seen.setdefault(id(fn), (name, fn))
    return list(seen.values())


def _clear():
    for _name, fn in _unique_caches():
        fn.cache_clear()


class TestFix71(unittest.TestCase):
    def test_long_keys_not_retained(self):
        self.assertGreaterEqual(len(_norm_caches()), 50)
        _clear()
        for i in range(60):
            avatar._v87_norm(
                ("voice%d " % i + "lighthouse keeper harbour " * 400)
                [:11000])
        for name, fn in _unique_caches():
            self.assertEqual(fn.cache_info().currsize, 0, name)

    def test_short_flood_byte_bounded(self):
        _clear()
        for i in range(3000):
            avatar._v87_norm(("s%d " % i + "word " * 200)[:1000])
        total_entries = sum(
            fn.cache_info().currsize
            for _n, fn in _unique_caches())
        # ~1000-char keys: byte bound, not 55 x 4096 entries
        self.assertLessEqual(total_entries * 1000, 2100000)
        self.assertLessEqual(total_entries, 4096)

    def test_norm_equivalence_corpus(self):
        corpus = [
            "Lighthouse Keeper!", "password managers compared",
            "hotel room number is sunflower", "CamelCaseWord",
            "cafe\u0301 de\u0301ja\u0300 vu", "stream-key: abc123",
            "x" * 5000, "word " * 600, "", "  spaces  ",
            "Y29uZmlybWF0aW9uIGNvZGU", "na\u00efve fa\u00e7ade",
        ]
        for txt in corpus:
            want = avatar._v32_norm(txt)
            for name in ("_v33_norm", "_v56_norm", "_v87_norm"):
                self.assertEqual(getattr(avatar, name)(txt), want,
                                 (name, txt[:40]))
        for bad in (None, 123, ["x"], {"a": 1}):
            self.assertEqual(avatar._v87_norm(bad),
                             avatar._v32_norm(bad))

    def test_legit_and_secret_after_flood(self):
        for i in range(30):
            avatar._v87_norm("flood%d " % i + "lorem ipsum " * 900)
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

    def test_cache_still_caches_short(self):
        _clear()
        avatar._v87_norm("lighthouse keeper")
        avatar._v87_norm("lighthouse keeper")
        hits = sum(fn.cache_info().hits
                   for _n, fn in _unique_caches())
        self.assertGreaterEqual(hits, 1)


if __name__ == "__main__":
    unittest.main()
