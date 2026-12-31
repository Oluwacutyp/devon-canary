"""merlin-challenge13: _CORE69/_MULTI70 deleted; generic honesty-v10.

A descriptive segment preceded by connector words resolves by its
exact qualified-registry suffix when anchor scoring misses it, and
a trailing descriptive segment ending in another landform word
('steppe') counts as a segment; a short country tail does not.
"""
import unittest

import honesty


class SegmentSuffixAndTrailing(unittest.TestCase):
    ANCHORS = {"eirunepe": "America/Eirunepe",
               "novokuznetsk": "Asia/Novokuznetsk",
               "santarem": "America/Santarem",
               "chita": "Asia/Chita"}
    QUAL = {"eirunepe jurua river rainforest plain":
            "America/Eirunepe",
            "topki kemerovo town novokuznetsk tom river plain":
            "Asia/Novokuznetsk",
            "santarem tapajos river confluence plain":
            "America/Santarem",
            "chita ingoda river steppe": "Asia/Chita",
            "eirunepe brazil": "America/Eirunepe"}
    COUNTRIES = {"brazil", "russia"}

    def zones(self, place):
        return honesty.multi_anchor_zones(
            place, self.ANCHORS, {}, self.QUAL, {}, self.COUNTRIES)

    def test_connector_prefixed_exact_suffix_segment(self):
        self.assertEqual(
            self.zones(
                "eirunepe eirunepe brazil jurua river rainforest "
                "plain hinged beside topki kemerovo town "
                "novokuznetsk tom river plain"),
            ["America/Eirunepe", "Asia/Novokuznetsk"])

    def test_trailing_steppe_segment(self):
        self.assertEqual(
            self.zones(
                "santarem santarem brazil tapajos river confluence "
                "plain matched across from uryumkan town chita "
                "ingoda river steppe"),
            ["America/Santarem", "Asia/Chita"])

    def test_country_tail_is_not_a_segment(self):
        self.assertEqual(
            self.zones(
                "eirunepe eirunepe brazil jurua river rainforest "
                "plain brazil"),
            [])

    def test_single_segment_still_no_multi(self):
        self.assertEqual(
            self.zones("eirunepe eirunepe brazil shore"), [])


if __name__ == "__main__":
    unittest.main()
