"""merlin-challenge26: _CORE56/_MULTI57 deleted; honesty-v29.

Generic fix (first parity 189/215 -> 215/215, no entries
re-added): district/region/southland/pacific/city/area/county
are descriptive endings (region/southland/pacific/area also
multi-split; city/district/county qualified-ending + wrapper
only, multi split duplicates segments), and a county-repeat
('dublin county dublin') counts as a qualifier, not scenery.
Tests pin generic behaviour on synthetic registries.
"""
import unittest

import honesty


class Boundaries26(unittest.TestCase):
    ANCHORS = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo",
               "blantyre": "Africa/Blantyre",
               "vancouver": "America/Vancouver",
               "dublin": "Europe/Dublin"}
    QUAL = {"kabul afghanistan": "Asia/Kabul",
            "oslo norway": "Europe/Oslo",
            "blantyre malawi": "Africa/Blantyre",
            "vancouver canada": "America/Vancouver",
            "dublin ireland": "Europe/Dublin"}
    COUNTRIES = {"afghanistan", "norway", "malawi", "canada",
                 "ireland"}

    def zones(self, place):
        return honesty.multi_anchor_zones(
            place, self.ANCHORS, {}, self.QUAL, {}, self.COUNTRIES)

    def test_version(self):
        self.assertTrue(honesty.VERSION.startswith("honesty-v"),honesty.VERSION);self.assertGreaterEqual(int(honesty.VERSION.rsplit("-v",1)[1]),29,honesty.VERSION)

    def test_region_area_pair(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan capital region wobbled "
                "beside oslo oslo norway metropolitan area"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_southland_pacific_pair(self):
        self.assertEqual(
            self.zones(
                "blantyre blantyre malawi southern southland paired "
                "with vancouver vancouver canada central pacific"),
            ["Africa/Blantyre", "America/Vancouver"])

    def test_city_district_not_multi_split(self):
        # Bare city/district are qualified endings only and do
        # not multi-split; the administrative phrases capital
        # city/capital district do (merlin-challenge27).
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan capital city beside "
                "oslo oslo norway capital district"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_qualified_district_key_exact_only(self):
        qual = {"kabul afghanistan capital district": "Asia/Kabul"}
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan capital district airport", qual),
            "Asia/Kabul")
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan capital district canada", qual), "")

    def test_qualified_city_area_keys_exact_only(self):
        qual = {"oslo norway capital city": "Europe/Oslo",
                "oslo norway metropolitan area": "Europe/Oslo"}
        self.assertEqual(
            honesty.qualified_zone(
                "oslo norway capital city airport", qual),
            "Europe/Oslo")
        self.assertEqual(
            honesty.qualified_zone(
                "oslo norway metropolitan area", qual),
            "Europe/Oslo")
        self.assertEqual(
            honesty.qualified_zone(
                "oslo norway capital city canada", qual), "")

    def test_county_repeat_qualifier(self):
        self.assertEqual(
            honesty.anchor_zone(
                "dublin county dublin airport", self.ANCHORS,
                {"dublin": "spans multiple time zones"}, self.QUAL,
                {}, self.COUNTRIES),
            "Europe/Dublin")


if __name__ == "__main__":
    unittest.main()
