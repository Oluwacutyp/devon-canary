"""merlin-challenge27: _CORE55/_MULTI56 deleted; honesty-v29.

Generic fix (first parity 191/215 -> 215/215, no entries
re-added): southcentral/province/range and the administrative
phrases capital district/federal district/capital city are
descriptive segment boundaries (bare city/district still do
not multi-split); an exact qualified-registry key plus a
trailing 'airport' resolves whatever its ending; consecutive
segments whose rejoined suffix is an exact registry key are
one place spanning internal boundary words.
Tests pin generic behaviour on synthetic registries.
"""
import unittest

import honesty


class Boundaries27(unittest.TestCase):
    ANCHORS = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo",
               "blantyre": "Africa/Blantyre",
               "vancouver": "America/Vancouver"}
    QUAL = {"kabul afghanistan": "Asia/Kabul",
            "oslo norway": "Europe/Oslo",
            "blantyre malawi": "Africa/Blantyre",
            "vancouver canada": "America/Vancouver"}
    COUNTRIES = {"afghanistan", "norway", "malawi", "canada"}

    def zones(self, place, qual=None):
        return honesty.multi_anchor_zones(
            place, self.ANCHORS, {}, qual or self.QUAL, {},
            self.COUNTRIES)

    def test_version(self):
        self.assertTrue(honesty.VERSION.startswith("honesty-v"),honesty.VERSION);self.assertGreaterEqual(int(honesty.VERSION.rsplit("-v",1)[1]),29,honesty.VERSION)

    def test_southcentral_province_pair(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan southcentral wobbled "
                "beside oslo oslo norway province"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_range_capital_district_pair(self):
        self.assertEqual(
            self.zones(
                "blantyre blantyre malawi front range paired "
                "with vancouver vancouver canada capital district"),
            ["Africa/Blantyre", "America/Vancouver"])

    def test_federal_district_capital_city_pair(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan federal district beside "
                "oslo oslo norway capital city"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_bare_city_district_not_multi_split(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan city beside "
                "oslo oslo norway district"),
            [])

    def test_exact_key_plus_airport_any_ending(self):
        qual = {"kabul afghanistan highlands": "Asia/Kabul"}
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan highlands airport", qual),
            "Asia/Kabul")
        # No airport tail and no descriptive ending: no lookup.
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan highlands", qual), "")
        # Contained-but-not-exact never resolves, wrong tail too.
        self.assertEqual(
            honesty.qualified_zone(
                "x kabul afghanistan highlands airport", qual), "")
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan highlands canada airport",
                qual), "")

    def test_exact_key_spanning_internal_boundaries(self):
        qual = dict(self.QUAL)
        qual["oslo fjord island central pacific"] = "Europe/Oslo"
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan capital district beside "
                "oslo fjord island central pacific", qual),
            ["Asia/Kabul", "Europe/Oslo"])


if __name__ == "__main__":
    unittest.main()
