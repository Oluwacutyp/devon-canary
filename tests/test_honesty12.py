"""merlin-challenge12: _CORE70/_MULTI71 deleted; generic honesty-v9.

One place described across an internal boundary word ('lower
north shore town blanc sablon ... shore') collapses to one zone
entry; two distinct towns sharing a zone keep both entries.
"""
import unittest

import honesty


class InternalBoundaryCollapse(unittest.TestCase):
    ANCHORS = {"blanc sablon": "America/Blanc-Sablon",
               "nuuk": "America/Nuuk",
               "danmarkshavn": "America/Nuuk",
               "qaanaaq": "America/Nuuk"}
    QUAL = {"blanc sablon quebec": "America/Blanc-Sablon",
            "nuuk greenland": "America/Nuuk",
            "danmarkshavn greenland": "America/Nuuk",
            "qaanaaq greenland": "America/Nuuk"}
    COUNTRIES = {"quebec", "greenland"}

    def zones(self, place):
        return honesty.multi_anchor_zones(
            place, self.ANCHORS, {}, self.QUAL, {}, self.COUNTRIES)

    def test_one_place_split_by_internal_shore_collapses(self):
        self.assertEqual(
            self.zones(
                "lourdes de blanc sablon quebec lower north shore "
                "town blanc sablon strait quebec shore clamped "
                "beside maniitsoq town nuuk nuuk greenland shore"),
            ["America/Blanc-Sablon", "America/Nuuk"])

    def test_same_zone_distinct_towns_keep_both(self):
        self.assertEqual(
            self.zones(
                "danmarkshavn danmarkshavn greenland fjord shore "
                "coupled opposite qaanaaq qaanaaq greenland shore"),
            ["America/Nuuk", "America/Nuuk"])

    def test_single_segment_still_no_multi(self):
        self.assertEqual(
            self.zones("blanc sablon blanc sablon quebec shore"), [])


if __name__ == "__main__":
    unittest.main()
