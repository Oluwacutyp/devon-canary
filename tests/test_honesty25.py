"""merlin-challenge25: _CORE57/_MULTI58 deleted; honesty-v29.

Generic fix (first parity 211/223 -> 223/223, no entries
re-added): lakeshore/parkland/site/room/confluence/basin are
descriptive segment boundaries like shore/plain/coast/...
(multi split, qualified exact endings, wrapper preempt).
Tests pin generic behaviour on synthetic registries, not
deleted phrases.
"""
import unittest

import honesty


class Boundaries25(unittest.TestCase):
    ANCHORS = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo",
               "blantyre": "Africa/Blantyre",
               "vancouver": "America/Vancouver",
               "amman": "Asia/Amman"}
    QUAL = {"kabul afghanistan": "Asia/Kabul",
            "oslo norway": "Europe/Oslo",
            "blantyre malawi": "Africa/Blantyre",
            "vancouver canada": "America/Vancouver",
            "amman jordan": "Asia/Amman"}
    COUNTRIES = {"afghanistan", "norway", "malawi", "canada",
                 "jordan"}

    def zones(self, place):
        return honesty.multi_anchor_zones(
            place, self.ANCHORS, {}, self.QUAL, {}, self.COUNTRIES)

    def test_version(self):
        self.assertTrue(honesty.VERSION.startswith("honesty-v"),honesty.VERSION);self.assertGreaterEqual(int(honesty.VERSION.rsplit("-v",1)[1]),29,honesty.VERSION)

    def test_confluence_basin_pair(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan river confluence wobbled "
                "beside oslo oslo norway river basin"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_lakeshore_parkland_pair(self):
        self.assertEqual(
            self.zones(
                "blantyre blantyre malawi lake lakeshore paired "
                "with vancouver vancouver canada green parkland"),
            ["Africa/Blantyre", "America/Vancouver"])

    def test_site_room_pair(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan test site versus "
                "amman amman jordan clock room"),
            ["Asia/Kabul", "Asia/Amman"])

    def test_single_confluence_no_multi(self):
        self.assertEqual(
            self.zones("kabul kabul afghanistan river confluence"),
            [])

    def test_qualified_lakeshore_key_exact_only(self):
        qual = {"kabul afghanistan lake lakeshore": "Asia/Kabul"}
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan lake lakeshore airport", qual),
            "Asia/Kabul")
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan lake lakeshore canada", qual), "")

    def test_qualified_basin_key_exact_only(self):
        qual = {"oslo norway river basin": "Europe/Oslo"}
        self.assertEqual(
            honesty.qualified_zone("oslo norway river basin", qual),
            "Europe/Oslo")
        self.assertEqual(
            honesty.qualified_zone(
                "oslo norway river basin canada", qual), "")


if __name__ == "__main__":
    unittest.main()
