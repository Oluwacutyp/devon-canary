"""merlin-challenge10: _CORE72/_MULTI73 deleted; generic honesty-v7.

Same-zone segment pairs keep both entries; an anchor mention
followed by a non-home country/region word is region scenery.
"""
import unittest

import honesty


class SameZonePair(unittest.TestCase):
    ANCHORS = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
    QUAL = {"kabul afghanistan": "Asia/Kabul",
            "oslo norway": "Europe/Oslo"}

    def zones(self, place):
        return honesty.multi_anchor_zones(
            place, self.ANCHORS, {}, self.QUAL, {}, set())

    def test_two_segments_same_zone_keep_both(self):
        self.assertEqual(
            self.zones("kabul kabul afghanistan gardens shore "
                       "wobbled beside kabul kabul afghanistan "
                       "gardens shore"),
            ["Asia/Kabul", "Asia/Kabul"])

    def test_single_segment_not_multi(self):
        self.assertEqual(
            self.zones("kabul kabul afghanistan gardens shore"), [])

    def test_unresolved_segment_not_guessed(self):
        self.assertEqual(
            self.zones("nowhereville nowhere shore "
                       "oslo oslo norway fjord shore"), [])


class RegionScenery(unittest.TestCase):
    # 'baja' the Hungarian town vs 'baja california' the region:
    # synthetic registries, no phrase lexicon.
    ANCHORS = {"baja": "Europe/Budapest",
               "ensenada": "America/Tijuana",
               "kabul": "Asia/Kabul"}
    QUAL = {"ensenada pacific": "America/Tijuana",
            "kabul afghanistan": "Asia/Kabul"}
    COUNTRIES = {"california", "afghanistan", "hungary"}

    def zone(self, place):
        return honesty.anchor_zone(place, self.ANCHORS, {},
                                   self.QUAL, {}, self.COUNTRIES)

    def test_region_name_scenery_does_not_outscore_place(self):
        self.assertEqual(
            self.zone("san antonio baja baja california pacific "
                      "town ensenada baja california pacific "
                      "coastal shore"),
            "America/Tijuana")

    def test_home_country_mention_still_counts(self):
        self.assertEqual(
            self.zone("kabul afghanistan gardens town kabul shore"),
            "Asia/Kabul")

    def test_bare_region_anchor_with_home_still_resolves(self):
        self.assertEqual(
            self.zone("baja baja hungary town baja shore"),
            "Europe/Budapest")


if __name__ == "__main__":
    unittest.main()
