"""merlin-challenge29: _CORE53/_MULTI54 deleted; honesty-v29.

No new mechanism needed: first parity run after deletion was
already 234/234 (232 exact, 2 both-zones-now-returned). The
challenge1-28 mechanisms (anchor/qualified descriptive
resolution, multi-segment boundary splitting, exact registry
spans, accented fold, local-time tail, region scenery) cover
the whole generation as-is; no entries re-added. Tests pin
that generic behaviour on synthetic registries.
"""
import unittest

import honesty


class Coverage29(unittest.TestCase):
    ANCHORS = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo",
               "blantyre": "Africa/Blantyre",
               "vancouver": "America/Vancouver"}
    QUAL = {"kabul kabul afghanistan": "Asia/Kabul",
            "oslo oslo norway": "Europe/Oslo",
            "blantyre blantyre malawi": "Africa/Blantyre",
            "vancouver vancouver canada": "America/Vancouver"}
    COUNTRIES = {"afghanistan", "norway", "malawi", "canada"}

    def zones(self, place, qual=None):
        return honesty.multi_anchor_zones(
            place, self.ANCHORS, {}, qual or self.QUAL, {},
            self.COUNTRIES)

    def test_version(self):
        self.assertTrue(honesty.VERSION.startswith("honesty-v"),honesty.VERSION);self.assertGreaterEqual(int(honesty.VERSION.rsplit("-v",1)[1]),29,honesty.VERSION)

    def test_descriptive_pair_both_zones(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan shore wobbled beside "
                "oslo oslo norway shore"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_exact_spans_no_boundary(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan along with "
                "oslo oslo norway"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_single_place_not_a_pair(self):
        self.assertEqual(
            self.zones("kabul kabul afghanistan"), [])

    def test_qualified_exact_only(self):
        qual = {"kabul kabul afghanistan land": "Asia/Kabul"}
        self.assertEqual(
            honesty.qualified_zone(
                "kabul kabul afghanistan land", qual),
            "Asia/Kabul")
        self.assertEqual(
            honesty.qualified_zone(
                "x kabul kabul afghanistan land", qual), "")


if __name__ == "__main__":
    unittest.main()
