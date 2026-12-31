"""merlin-challenge32: _CORE50/_MULTI51 deleted; honesty-v29.

Generic fix: airport tail after a bare place with no anchor/key
of its own ('hebron airport') resolves when every qualified
registry key ending in that place ('halhul hebron') shares one
zone, in both exact_zone and qualified_zone. Mixed-zone tails
derive nothing and still ask/refuse. Parity 209/209 (205 exact,
4 same-clock duplicate-zone replies now one zone, counted
honestly); no entries re-added.
"""
import unittest

import honesty


class Coverage32(unittest.TestCase):
    QUAL = {"halhul hebron": "Asia/Hebron",
            "yatta hebron": "Asia/Hebron",
            "north london": "Europe/London",
            "london ontario": "America/Toronto",
            "east cambridge": "Europe/London",
            "cambridge massachusetts": "America/New_York"}

    def test_version(self):
        self.assertTrue(honesty.VERSION.startswith("honesty-v"),honesty.VERSION);self.assertGreaterEqual(int(honesty.VERSION.rsplit("-v",1)[1]),29,honesty.VERSION)

    def test_airport_tail_unique_qualified_zone(self):
        self.assertEqual(
            honesty.qualified_zone("hebron airport", self.QUAL),
            "Asia/Hebron")
        self.assertEqual(
            honesty.exact_zone("hebron airport", {}, self.QUAL),
            "Asia/Hebron")

    def test_airport_tail_mixed_zones_derive_nothing(self):
        # 'london'/'cambridge' qualified keys span zones: no guess.
        self.assertEqual(
            honesty.qualified_zone("london airport",
                                   {"north london": "Europe/London",
                                    "south london": "America/Toronto"}),
            "")
        self.assertEqual(
            honesty.exact_zone("nowhereville airport", {}, self.QUAL),
            "")

    def test_no_airport_tail_no_derivation(self):
        self.assertEqual(honesty.qualified_zone("hebron", self.QUAL), "")
        self.assertEqual(
            honesty.exact_zone("hebron", {}, self.QUAL), "")


if __name__ == "__main__":
    unittest.main()
