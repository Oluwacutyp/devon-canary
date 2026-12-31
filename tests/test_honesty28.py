"""merlin-challenge28: _CORE54/_MULTI55 deleted; honesty-v29.

Generic fix (first parity 226/235 -> 235/235, no entries
re-added): 'land' is a descriptive segment boundary and
'atoll' an exact qualified-key ending; town/village/lane are
wrapper triggers; and a phrase naming two places whose
segment endings are not landform boundaries still contains
two exact qualified-registry spans (>=3 words, distinct
zones, longest non-overlapping), which return both zones.
A single exact span, a contained shorter key, or a city plus
its same-zone country tail never becomes a pair.
Tests pin generic behaviour on synthetic registries.
"""
import unittest

import honesty


class Boundaries28(unittest.TestCase):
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

    def test_land_boundary_pair(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan land wobbled beside "
                "oslo oslo norway"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_atoll_qualified_ending(self):
        qual = {"kabul kabul afghanistan atoll": "Asia/Kabul"}
        self.assertEqual(
            honesty.qualified_zone(
                "kabul kabul afghanistan atoll", qual),
            "Asia/Kabul")
        self.assertEqual(
            honesty.qualified_zone(
                "x kabul kabul afghanistan atoll", qual), "")

    def test_exact_spans_no_boundary(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan compared with "
                "oslo oslo norway"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_single_exact_span_not_a_pair(self):
        self.assertEqual(
            self.zones("kabul kabul afghanistan"), [])

    def test_contained_shorter_key_not_double_counted(self):
        qual = dict(self.QUAL)
        qual["kabul afghanistan"] = "Asia/Kabul"
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan beside "
                "blantyre blantyre malawi", qual),
            ["Asia/Kabul", "Africa/Blantyre"])

    def test_same_zone_country_tail_not_a_pair(self):
        qual = {"abu dhabi": "Asia/Dubai",
                "united arab emirates": "Asia/Dubai"}
        self.assertEqual(
            self.zones(
                "abu dhabi city dubai emirate of dubai, "
                "united arab emirates", qual),
            [])


if __name__ == "__main__":
    unittest.main()
