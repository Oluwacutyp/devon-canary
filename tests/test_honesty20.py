"""merlin-challenge20: _CORE62/_MULTI63 deleted; honesty-v29.

Generic fix: foothills is a descriptive segment boundary in
multi_anchor_zones (and an exact qualified-key ending) like
shore/plain/coast/valley/delta/reef/strait/plateau/estuary/bend/
harbour/taiga/steppe/lagoon/archipelago/island, whatever connector
joins the segments. Parity 213/213 exact over every deleted entry.
Tests pin generic behaviour on synthetic registries, not the
deleted phrases.
"""
import unittest

import honesty


class FoothillsBoundary(unittest.TestCase):
    ANCHORS = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo",
               "blantyre": "Africa/Blantyre",
               "vancouver": "America/Vancouver"}
    QUAL = {"kabul afghanistan": "Asia/Kabul",
            "oslo norway": "Europe/Oslo",
            "blantyre malawi": "Africa/Blantyre",
            "vancouver canada": "America/Vancouver"}
    COUNTRIES = {"afghanistan", "norway", "malawi", "canada"}

    def zones(self, place):
        return honesty.multi_anchor_zones(
            place, self.ANCHORS, {}, self.QUAL, {}, self.COUNTRIES)

    def test_version(self):
        self.assertTrue(honesty.VERSION.startswith("honesty-v"),honesty.VERSION);self.assertGreaterEqual(int(honesty.VERSION.rsplit("-v",1)[1]),29,honesty.VERSION)

    def test_foothills_plateau_pair(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan gardens foothills flanking "
                "oslo oslo norway fjord plateau"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_foothills_shore_pair(self):
        self.assertEqual(
            self.zones(
                "blantyre blantyre malawi soche foothills paired "
                "alongside vancouver vancouver canada stanley shore"),
            ["Africa/Blantyre", "America/Vancouver"])

    def test_single_foothills_no_multi(self):
        self.assertEqual(
            self.zones("kabul kabul afghanistan gardens foothills"), [])

    def test_qualified_foothills_key_exact_only(self):
        qual = {"kabul afghanistan gardens foothills": "Asia/Kabul"}
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan gardens foothills", qual),
            "Asia/Kabul")
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan gardens foothills canada", qual), "")


if __name__ == "__main__":
    unittest.main()
