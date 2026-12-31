"""fix108: alternation mandatory-literal prefilter + reserved scan.

Motion first _clean still compiled 478 patterns (~0.96s) because
476 patterns are alternation-shaped and fix107's scanner returned
None for them. _mandatory_literal now returns an any-of tuple when
every alternation branch has a mandatory literal; absent iff every
alt is absent (exact). Reserved membership copied each ~15MB
alternation string per miss ("|"+alt+"|"); boundary check now
scans in place.
"""
import os
import re as _re
import sys
import tracemalloc
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("DEVON_MOCK", "1")

import motion  # noqa: E402


class TestAlternationPrefilter(unittest.TestCase):
    def test_mandatory_alternation_shapes(self):
        m = motion._mandatory_literal
        self.assertEqual(set(m(r"\b(code|password|secret)\b")),
                         {"code", "password", "secret"})
        self.assertEqual(set(m(r"(?:the\s+)?(?:sprinkle|polish|brush)")),
                         {"sprinkle", "polish", "brush"})
        # optional alternation contributes nothing
        self.assertEqual(m(r"(?:foo|bar)?bazqux"), "bazqux")
        # branch without a mandatory literal -> no condition
        self.assertIsNone(m(r"(?:foo|b.r)"))
        self.assertIsNone(m(r"(?:foo|)"))
        # lookaround contents discarded
        self.assertEqual(m(r"(?=secret)public"), "public")
        # quantifier adjacency traps stay exact
        self.assertIn(m(r"https?://example"), ("http", "example", "://example"))
        self.assertEqual(m(r"password-?wise"), "password")

    def test_absent_implies_no_match_traps(self):
        cases = [
            (r"\b(code|password|secret)\b", "the code is x"),
            (r"\b(code|password|secret)\b", "nothing here"),
            (r"(?:foo|bar)?bazqux", "bazqux"),
            (r"(?:foo|bar)+baz", "barbaz"),
            (r"password-?wise", "passwordwise"),
            (r"password-?wise", "password-wise"),
            (r"https?://example", "http://example"),
            (r"(?i)\b(Code|Pin)\b", "the PIN is 1"),
        ]
        for pat, s in cases:
            cache = motion._ReCache()
            if cache._absent(pat, s, 0):
                self.assertIsNone(_re.search(pat, s), (pat, s))
            # sub through the cache equals stdlib sub
            self.assertEqual(cache.sub(pat, "X", s),
                             _re.sub(pat, "X", s), (pat, s))

    def test_first_clean_compiles_few_patterns(self):
        # Fresh module state is approximated by a fresh cache count
        # via subprocess-free bound: the shared cache after the
        # suite's cleans stays far below the fix107 478.
        motion._clean("hello world this is a simple test message")
        self.assertLessEqual(len(motion.re._c), 300)


class TestReservedScan(unittest.TestCase):
    def test_membership_and_no_deck_import(self):
        import app
        r = app._FACET_RESERVED
        self.assertFalse("zzqqxunknown" in r)
        self.assertFalse("travel" in r)   # common purpose
        self.assertFalse("gala" in r)     # excluded
        self.assertTrue("sauriannesss" in r)  # derived form
        self.assertNotIn("lexicon_deck", sys.modules)

    def test_miss_scan_allocates_little(self):
        import app
        r = app._FACET_RESERVED
        self.assertFalse("zzqqxunknown" in r)  # warm alt strings
        tracemalloc.start()
        try:
            self.assertFalse("anotherunknownword" in r)
            _cur, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        # fix107 copied ~15MB per alt string per miss (peak tens
        # of MB); in-place scan allocates almost nothing.
        self.assertLess(peak, 4 * 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
