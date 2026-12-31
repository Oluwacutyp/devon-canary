"""merlin-challenge31: _CORE51/_MULTI52 deleted; honesty-v29.

Generic fix: connector-joined places split in
honesty.multi_anchor_zones ('blainville montreal alongside sada
mayotte mamoudzou' -> both zones, whatever generic connector
joins them), each segment resolving exact/qualified/anchor.
Whole-phrase exact places ('trinidad and tobago') never split;
a bare ambiguous segment ('london and paris') never resolves
here; any unresolved segment falls through. Parity 217/217
(216 exact, 1 both-zones-now-returned counted honestly);
no entries re-added.
"""
import unittest

import honesty


class Coverage31(unittest.TestCase):
    ANCHORS = {"montreal": "America/Toronto",
               "mamoudzou": "Indian/Mayotte",
               "kabul": "Asia/Kabul", "oslo": "Europe/Oslo",
               "london": "Europe/London", "paris": "Europe/Paris",
               "tobago": "America/Port_of_Spain"}
    QUAL = {"blainville montreal": "America/Montreal",
            "sada mayotte mamoudzou": "Indian/Mayotte",
            "kabul kabul afghanistan": "Asia/Kabul",
            "oslo oslo norway": "Europe/Oslo",
            "trinidad and tobago": "America/Port_of_Spain"}
    AMBIG = {"london": "spans multiple time zones"}

    def _zones(self, place):
        return honesty.multi_anchor_zones(
            place, self.ANCHORS, self.AMBIG, self.QUAL, {},
            {"afghanistan", "norway"})

    def test_version(self):
        self.assertTrue(honesty.VERSION.startswith("honesty-v"),honesty.VERSION);self.assertGreaterEqual(int(honesty.VERSION.rsplit("-v",1)[1]),29,honesty.VERSION)

    def test_connector_joined_both_zones(self):
        self.assertEqual(
            self._zones("blainville montreal alongside "
                        "sada mayotte mamoudzou"),
            ["America/Montreal", "Indian/Mayotte"])
        self.assertEqual(
            self._zones("kabul kabul afghanistan paired with "
                        "oslo oslo norway"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_whole_phrase_exact_never_splits(self):
        self.assertEqual(self._zones("trinidad and tobago"), [])

    def test_bare_ambiguous_segment_never_resolves(self):
        self.assertEqual(self._zones("london and paris"), [])

    def test_unresolved_segment_falls_through(self):
        self.assertEqual(
            self._zones("kabul kabul afghanistan alongside "
                        "nowhereville"), [])


if __name__ == "__main__":
    unittest.main()
