"""merlin-challenge21: _CORE61/_MULTI62 deleted; honesty-v29.

Generic fixes: upland/floodplain are descriptive segment boundaries
like shore/plain/coast/.../foothills; '<place> city/town <anchor>'
describes the place before the descriptor, the anchor after it
carries the zone (only when a different-zone anchor follows, so
'new york city' alone still counts). Parity 243/243 exact over
every deleted entry. Tests pin generic behaviour on synthetic
registries, not the deleted phrases.
"""
import unittest

import honesty


class UplandFloodplainBoundary(unittest.TestCase):
    ANCHORS = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo",
               "blantyre": "Africa/Blantyre",
               "vancouver": "America/Vancouver",
               "new norfolk": "Pacific/Norfolk",
               "hobart": "Australia/Hobart",
               "new york": "America/New_York"}
    QUAL = {"kabul afghanistan": "Asia/Kabul",
            "oslo norway": "Europe/Oslo",
            "blantyre malawi": "Africa/Blantyre",
            "vancouver canada": "America/Vancouver",
            "hobart tasmania": "Australia/Hobart",
            "hobart derwent": "Australia/Hobart",
            "new york usa": "America/New_York"}
    COUNTRIES = {"afghanistan", "norway", "malawi", "canada"}

    def zones(self, place):
        return honesty.multi_anchor_zones(
            place, self.ANCHORS, {}, self.QUAL, {}, self.COUNTRIES)

    def test_version(self):
        self.assertTrue(honesty.VERSION.startswith("honesty-v"),honesty.VERSION);self.assertGreaterEqual(int(honesty.VERSION.rsplit("-v",1)[1]),29,honesty.VERSION)

    def test_upland_estuary_pair(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan gardens upland flanking "
                "oslo oslo norway fjord estuary plain"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_floodplain_shore_pair(self):
        self.assertEqual(
            self.zones(
                "blantyre blantyre malawi soche floodplain paired "
                "alongside vancouver vancouver canada stanley shore"),
            ["Africa/Blantyre", "America/Vancouver"])

    def test_single_upland_no_multi(self):
        self.assertEqual(
            self.zones("kabul kabul afghanistan gardens upland"), [])

    def test_qualified_upland_key_exact_only(self):
        qual = {"kabul afghanistan gardens upland": "Asia/Kabul"}
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan gardens upland", qual),
            "Asia/Kabul")
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan gardens upland canada", qual), "")

    def test_town_descriptor_scenery(self):
        # Described place before 'town' is scenery; anchor after
        # the descriptor carries the zone.
        self.assertEqual(
            honesty.anchor_zone(
                "new norfolk town hobart derwent shore",
                self.ANCHORS, {}, self.QUAL, {}, self.COUNTRIES),
            "Australia/Hobart")

    def test_city_alone_still_counts(self):
        self.assertEqual(
            honesty.anchor_zone(
                "new york new york usa city shore",
                self.ANCHORS, {}, self.QUAL, {}, self.COUNTRIES),
            "America/New_York")


if __name__ == "__main__":
    unittest.main()
