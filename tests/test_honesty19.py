"""merlin-challenge19: _CORE63/_MULTI64 deleted; honesty-v29.

Generic fix: harbour/taiga/steppe/lagoon/archipelago/island are
descriptive segment boundaries in multi_anchor_zones (and exact
qualified-key endings) like shore/plain/coast/valley/delta/reef/
strait/plateau/estuary/bend, whatever connector joins the
segments. Parity 241/241 over every deleted entry (236 exact,
5 both-zones-now-returned where pre-deletion printed one zone
line). Tests pin generic behaviour on synthetic registries,
not the deleted phrases.
"""
import unittest

import honesty


class LandformBoundaries(unittest.TestCase):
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

    def test_harbour_shore_pair(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan gardens harbour wobbled "
                "beside oslo oslo norway fjord shore"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_taiga_plain_pair(self):
        self.assertEqual(
            self.zones(
                "blantyre blantyre malawi soche taiga "
                "inventedconnector vancouver vancouver canada "
                "stanley plain"),
            ["Africa/Blantyre", "America/Vancouver"])

    def test_steppe_lagoon_pair(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan gardens steppe paired "
                "up with oslo oslo norway fjord lagoon"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_archipelago_island_pair(self):
        self.assertEqual(
            self.zones(
                "blantyre blantyre malawi soche archipelago coupled "
                "up with vancouver vancouver canada stanley island"),
            ["Africa/Blantyre", "America/Vancouver"])

    def test_single_landform_no_multi(self):
        self.assertEqual(
            self.zones("kabul kabul afghanistan gardens harbour"), [])
        self.assertEqual(
            self.zones("kabul kabul afghanistan gardens island"), [])

    def test_qualified_landform_key_exact_only(self):
        qual = {"kabul afghanistan gardens harbour": "Asia/Kabul"}
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan gardens harbour", qual),
            "Asia/Kabul")
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan gardens harbour canada", qual), "")


if __name__ == "__main__":
    unittest.main()
