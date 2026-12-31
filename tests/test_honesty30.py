"""merlin-challenge30: _CORE52/_MULTI53 deleted; honesty-v29.

Generic fix: exact anchor + trailing 'airport' resolves through
honesty.exact_zone ('yul airport' -> the yul anchor zone), instead
of splitting into a known code plus an unknown 'airport' segment.
Contained-but-not-exact phrases still do not resolve through
exact_zone. Parity 220/220 (196 exact, 24 same-clock/both-zones
alias counted honestly, 21 improved airport/montreal keys whose
pre-deletion reply carried the zone plus an unknown/ambiguous
tail); no entries re-added.
"""
import unittest

import honesty


class Coverage30(unittest.TestCase):
    ANCHORS = {"yul": "America/Montreal", "kabul": "Asia/Kabul",
               "oslo": "Europe/Oslo"}
    QUAL = {"kabul kabul afghanistan": "Asia/Kabul",
            "oslo oslo norway": "Europe/Oslo"}

    def test_version(self):
        self.assertTrue(honesty.VERSION.startswith("honesty-v"),honesty.VERSION);self.assertGreaterEqual(int(honesty.VERSION.rsplit("-v",1)[1]),29,honesty.VERSION)

    def test_exact_anchor_airport_tail(self):
        self.assertEqual(
            honesty.exact_zone("yul airport", self.ANCHORS, {}),
            "America/Montreal")

    def test_airport_tail_not_contained_guess(self):
        self.assertEqual(
            honesty.exact_zone("x yul airport", self.ANCHORS, {}), "")
        self.assertEqual(
            honesty.exact_zone("nowhereville airport",
                               self.ANCHORS, {}), "")

    def test_descriptive_pair_both_zones(self):
        self.assertEqual(
            honesty.multi_anchor_zones(
                "kabul kabul afghanistan shore wobbled beside "
                "oslo oslo norway shore",
                self.ANCHORS, {}, self.QUAL, {},
                {"afghanistan", "norway"}),
            ["Asia/Kabul", "Europe/Oslo"])


if __name__ == "__main__":
    unittest.main()
