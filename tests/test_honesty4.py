"""Merlin-challenge4: _CORE78/_MULTI79 deleted; generic honesty-v3.
Unseen phrases only -- no deleted-table entries copied here."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import honesty


class TailCountry(unittest.TestCase):
    ANCHORS = {"accra": "Africa/Accra", "kabul": "Asia/Kabul"}
    QUAL = {"accra ghana": "Africa/Accra",
            "kabul afghanistan": "Asia/Kabul"}
    COUNTRIES = {"ghana", "guinea", "afghanistan", "norway"}

    def zone(self, place):
        return honesty.anchor_zone(place, self.ANCHORS, {},
                                   self.QUAL, {}, self.COUNTRIES)

    def test_country_word_inside_segment_is_scenery(self):
        # 'gulf of guinea' inside the descriptive segment must not
        # veto the accra anchor whose home qualifier is present.
        self.assertEqual(
            self.zone("accra accra ghana gulf of guinea town "
                      "accra beach ghana shore"),
            "Africa/Accra")

    def test_wrong_country_tail_after_shore_refused(self):
        self.assertEqual(
            self.zone("kabul kabul afghanistan shore norway"), "")

    def test_right_country_tail_after_shore_ok(self):
        self.assertEqual(
            self.zone("kabul kabul afghanistan shore afghanistan"),
            "Asia/Kabul")


class OverlappingMentions(unittest.TestCase):
    def test_adjacent_repeated_place_counts_both(self):
        # 'los angeles los angeles' shares a boundary space; the
        # short anchor 'los' must not outscore the real place.
        anchors = {"los": "Africa/Lagos",
                   "los angeles": "America/Los_Angeles"}
        qual = {"los angeles california": "America/Los_Angeles"}
        self.assertEqual(
            honesty.anchor_zone(
                "los angeles los angeles california town "
                "los angeles bay california shore",
                anchors, {}, qual, {}, set()),
            "America/Los_Angeles")


class QualifiedExact(unittest.TestCase):
    QUAL = {"remote isle atoll pacific shore": "Etc/GMT+12",
            "kabul afghanistan": "Asia/Kabul"}

    def test_anchorless_descriptive_exact(self):
        self.assertEqual(
            honesty.qualified_zone(
                "remote isle atoll pacific shore airport", self.QUAL),
            "Etc/GMT+12")

    def test_contained_key_not_used(self):
        self.assertEqual(
            honesty.qualified_zone(
                "somewhere kabul afghanistan shore", self.QUAL), "")

    def test_wrong_tail_never_matches(self):
        self.assertEqual(
            honesty.qualified_zone(
                "remote isle atoll pacific shore norway", self.QUAL),
            "")


class MultiSegment4(unittest.TestCase):
    ANCHORS = {"accra": "Africa/Accra", "oslo": "Europe/Oslo"}
    QUAL = {"accra ghana": "Africa/Accra", "oslo norway": "Europe/Oslo"}

    def test_scenery_country_segment_pair(self):
        self.assertEqual(
            honesty.multi_anchor_zones(
                "accra accra ghana gulf of guinea town accra shore "
                "wobbled beside oslo oslo norway fjord shore",
                self.ANCHORS, {}, self.QUAL, {},
                {"ghana", "guinea", "norway"}),
            ["Africa/Accra", "Europe/Oslo"])


if __name__ == "__main__":
    unittest.main()
