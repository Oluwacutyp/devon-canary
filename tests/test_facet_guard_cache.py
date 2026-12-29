"""Facet guard latency: giant word-list alternations must never
compile as regex per chat (measured 14.9s first fall-through, and
Python's 512-entry re cache evicted them under busy turns).
Guards are prefix regex + token-in-word-set, pinned in own caches."""
import re
import unittest

import app


class FacetGuardCache(unittest.TestCase):
    def test_cpat_is_set_guard_not_compiled_regex(self):
        for key in ("p0", "p1", "p5"):
            self.assertIsInstance(app._cpat(key), app._FacetGuard, key)
            self.assertIs(app._cpat(key), app._cpat(key))

    def test_guard_equivalent_to_compiled_regex_small_family(self):
        ws = app._alt_set(app._D67_ALT_B)  # 687 words, compiles fast
        alt = "|".join(sorted(ws))
        tests = ["hello", "please hello", "my hello is", "add my hello"]
        for w in sorted(ws)[:20]:
            tests += [w, w + " x", "please " + w, "my " + w + " is",
                      "delete " + w, "add my " + w, w + "2", w + "-x",
                      "x" + w, "note: " + w, "add task " + w]
        for prefix, tmpl, suffix in [
                (r"(?:please )?", r"(?:please )?(?:%s)\b", ""),
                (r"my ", r"my (?:%s) is\b", r" is\b")]:
            rx = re.compile(tmpl % alt)
            for t in tests:
                self.assertEqual(bool(rx.match(t)),
                                 app._guard(prefix, ws, t, suffix),
                                 (prefix, t))
        rx = re.compile(r"\b(?:%s)\b" % alt)
        for t in tests:
            self.assertEqual(bool(rx.search(t)), app._alt_any(ws, t), t)

    def test_facet_behaviour_and_eviction_proof(self):
        r = app._facet_chat({}, "tallage xyzzy frobnicate",
                            "tallage xyzzy frobnicate")
        self.assertEqual(r[1], "doors73.refused-compound")
        for i in range(700):  # evict Python's re cache like a busy turn
            re.compile(rf"evict{i}\b")
        r2 = app._facet_chat({}, "tallage xyzzy frobnicate",
                             "tallage xyzzy frobnicate")
        self.assertEqual(r2[1], "doors73.refused-compound")
        r3 = app._facet_chat({}, "tallage acme 4000", "tallage acme 4000")
        self.assertEqual(r3[1], "doors73.tallage")


if __name__ == "__main__":
    unittest.main()
