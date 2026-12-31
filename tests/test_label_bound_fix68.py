"""fix68 seed: label dictionary caches bounded under flood, both ways.

Secret direction: label+value still redacts after flood.
Legit direction: discussion exacts still restore after flood.
Bound: no avatar *_CACHE retains >8192 entries, a >1024-char key,
or >2M key chars; long-token is_label stays correct.
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import avatar  # noqa: E402


def _key_chars(k):
    if isinstance(k, tuple):
        return sum(len(x) for x in k if isinstance(x, str))
    return len(k) if isinstance(k, str) else 0


def _caches():
    out = {}
    for name, val in vars(avatar).items():
        if name.endswith("_CACHE") and isinstance(val, dict):
            if name in ("_V26_CACHE", "_V27_CACHE"):
                out[name + ":l"] = val.setdefault("l", {})
            elif val and all(isinstance(v, dict) for v in val.values()):
                for sub, d in val.items():
                    out[name + ":" + str(sub)] = d
            else:
                out[name] = val
    return out


class TestFix68(unittest.TestCase):
    def test_cache_flood_bounded(self):
        caches = _caches()
        self.assertGreaterEqual(len(caches), 10)
        for name, cache in caches.items():
            for i in range(9000):
                cache["flood%d-" % i + "x" * 600] = True
            cache["y" * 5000] = True
            self.assertLessEqual(len(cache), 8192, name)
            self.assertTrue(all(_key_chars(k) <= 1024
                                for k in cache), name)
            self.assertLessEqual(
                sum(_key_chars(k) for k in cache), 2000000, name)

    def test_voice_flood_no_long_keys_retained(self):
        for i in range(40):
            avatar.voice_plan(
                "flood%d " % i + "lorem ipsum dolor sit amet " * 400)
        for name in ("_F56_LABEL_VALUE_CACHE", "_F56_CLAIM_CACHE",
                     "_F56_CLEAN_CACHE", "_F56_IS_LABEL_CACHE"):
            cache = getattr(avatar, name)
            self.assertTrue(all(_key_chars(k) <= 1024
                                for k in cache), name)

    def test_long_token_is_label_correct(self):
        self.assertFalse(avatar._f56_is_label("z" * 3990 + "7"))
        # skeleton match preserved exactly as at base (psswrd)
        self.assertTrue(avatar._f56_is_label("a" * 3000 + "password"))
        self.assertTrue(avatar._f56_is_label("hotel room number"))
        self.assertTrue(avatar._f56_is_label("gift cdoe"))
        self.assertTrue(avatar._f56_is_label("Y29uZmlybWF0aW9uIGNvZGU"))
        self.assertFalse(avatar._f56_is_label("password managers"))

    def test_legit_and_secret_after_flood(self):
        for txt in ("password managers compared",
                    "warm blooded animals documentary",
                    "stream key safety tips for beginners"):
            self.assertEqual(avatar.voice_plan(txt)["text"], txt, txt)
            self.assertEqual(avatar._clean_text(txt), txt, txt)
        self.assertNotIn("sunflower", avatar.voice_plan(
            "hotel room number is sunflower")["text"])
        q = avatar.audience_queue([
            {"user": "a", "text": "hi"},
            {"user": "b", "text": "password: hunter2secret"},
            {"user": "c", "text": "yo"}], limit=5)
        self.assertNotIn("hunter2secret", json.dumps(q))
        texts = [r["text"] for r in q["queue"]]
        self.assertIn("hi", texts)
        self.assertIn("yo", texts)

    def test_label_dictionary_sizes_named(self):
        # construction is static/spec-family: no runtime growth path
        self.assertLess(len(avatar._F56_LABEL_FORMS), 5000)
        self.assertLess(len(avatar._F56_DELETES), 50000)


if __name__ == "__main__":
    unittest.main()
