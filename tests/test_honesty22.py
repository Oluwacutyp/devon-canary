"""merlin-challenge22: _CORE60/_MULTI61 deleted; honesty-v29.

No new mechanism needed: first parity after deletion was already
exact (221/221). The challenge1-21 mechanisms (anchor/qualified
descriptive resolution, multi-segment boundary splitting,
city/town descriptor scenery, accented fold, local-time tail,
region scenery) cover the whole generation as-is. Tests pin
generic behaviour on synthetic registries, not deleted phrases.
"""
import unittest

import honesty


class CoveredAsIs(unittest.TestCase):
    ANCHORS = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo",
               "blantyre": "Africa/Blantyre",
               "vancouver": "America/Vancouver",
               "amman": "Asia/Amman",
               "new york": "America/New_York"}
    QUAL = {"kabul afghanistan": "Asia/Kabul",
            "oslo norway": "Europe/Oslo",
            "blantyre malawi": "Africa/Blantyre",
            "vancouver canada": "America/Vancouver",
            "amman jordan": "Asia/Amman",
            "new york usa": "America/New_York"}
    COUNTRIES = {"afghanistan", "norway", "malawi", "canada",
                 "jordan"}

    def zones(self, place):
        return honesty.multi_anchor_zones(
            place, self.ANCHORS, {}, self.QUAL, {}, self.COUNTRIES)

    def test_version(self):
        self.assertTrue(honesty.VERSION.startswith("honesty-v"),honesty.VERSION);self.assertGreaterEqual(int(honesty.VERSION.rsplit("-v",1)[1]),29,honesty.VERSION)

    def test_plain_valley_pair(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan gardens plain flanking "
                "oslo oslo norway fjord valley"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_shore_foothills_pair(self):
        self.assertEqual(
            self.zones(
                "blantyre blantyre malawi soche shore paired "
                "alongside vancouver vancouver canada stanley "
                "foothills"),
            ["Africa/Blantyre", "America/Vancouver"])

    def test_single_plain_no_multi(self):
        self.assertEqual(
            self.zones("kabul kabul afghanistan gardens plain"), [])

    def test_qualified_plain_key_exact_only(self):
        qual = {"kabul afghanistan gardens plain": "Asia/Kabul"}
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan gardens plain", qual),
            "Asia/Kabul")
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan gardens plain canada", qual), "")

    def test_district_descriptor_anchor_carries(self):
        self.assertEqual(
            honesty.anchor_zone(
                "zarqa district amman jordan plateau hills",
                self.ANCHORS, {}, self.QUAL, {}, self.COUNTRIES),
            "Asia/Amman")

    def test_city_descriptor_scenery(self):
        self.assertEqual(
            honesty.anchor_zone(
                "fremantle city kabul afghanistan coastal plain",
                self.ANCHORS, {}, self.QUAL, {}, self.COUNTRIES),
            "Asia/Kabul")


if __name__ == "__main__":
    unittest.main()
