"""merlin-challenge11: _CORE71/_MULTI72 deleted; generic honesty-v8.

A multiword anchor followed by its region is qualifier usage, not
region scenery; a directional region anchor is scenery when the
town it qualifies is present.
"""
import unittest

import honesty


class MultiwordRegionQualifier(unittest.TestCase):
    ANCHORS = {"rainy river": "America/Rainy_River",
               "baja": "Europe/Budapest",
               "ensenada": "America/Tijuana"}
    QUAL = {"ensenada pacific": "America/Tijuana"}
    COUNTRIES = {"ontario", "california"}

    def zone(self, place):
        return honesty.anchor_zone(place, self.ANCHORS, {},
                                   self.QUAL, {}, self.COUNTRIES)

    def test_multiword_anchor_region_mention_counts(self):
        self.assertEqual(
            self.zone("burriss ontario rainy river district ontario "
                      "town fort frances rainy river ontario border "
                      "lake shore"),
            "America/Rainy_River")

    def test_single_word_region_scenery_still_scenery(self):
        self.assertEqual(
            self.zone("san antonio baja baja california pacific "
                      "town ensenada baja california pacific "
                      "coastal shore"),
            "America/Tijuana")


class DirectionalRegionAnchor(unittest.TestCase):
    ANCHORS = {"western australia": "Australia/Perth",
               "eucla": "Australia/Eucla"}
    QUAL = {"eucla australia": "Australia/Eucla"}
    COUNTRIES = {"australia"}

    def zone(self, place):
        return honesty.anchor_zone(place, self.ANCHORS, {},
                                   self.QUAL, {}, self.COUNTRIES)

    def test_region_anchor_does_not_outscore_town_it_qualifies(self):
        self.assertEqual(
            self.zone("madura pass western australia nullarbor "
                      "western australia town eucla nullarbor shore"),
            "Australia/Eucla")

    def test_region_anchor_alone_still_resolves(self):
        self.assertEqual(
            self.zone("western australia western australia shore"),
            "Australia/Perth")


if __name__ == "__main__":
    unittest.main()
