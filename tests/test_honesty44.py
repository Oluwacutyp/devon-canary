"""merlin-challenge44: _CORE38/_MULTI39 deleted; honesty-v62.

Exact registry place absent from the ambiguity registry is
not ambiguous ('merida', 'san pedro'); listed places still
ask. A multi segment that is itself an exact registry place
ending in city/district/county ('pickstock belize city') is
a real place name, not a bare ending. Parity 103/103
(_CORE38 68 + _MULTI39 35); no entries re-added.
"""
import unittest

import honesty


class Coverage44(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_exact_unambiguous_beats_generic_ambiguity(self):
        anchors = {"merida": "America/Merida",
                   "london": "Europe/London"}
        ambig = {"london": "spans multiple time zones"}
        self.assertEqual(
            honesty.exact_unambiguous_zone(
                "merida", anchors, ambig, {}),
            "America/Merida")
        self.assertEqual(
            honesty.exact_unambiguous_zone(
                "london", anchors, ambig, {}), "")
        self.assertEqual(
            honesty.exact_unambiguous_zone(
                "nowhereville", anchors, ambig, {}), "")

    def test_exact_city_segment_multi_both_zones(self):
        anchors = {"mazatlan": "America/Mazatlan",
                   "belize city": "America/Belize"}
        qualified = {"venadito mazatlan": "America/Mazatlan",
                     "pickstock belize city": "America/Belize"}
        self.assertEqual(
            honesty.multi_anchor_zones(
                "venadito mazatlan crosschecked against "
                "pickstock belize city",
                anchors, {}, qualified, {}, {}),
            ["America/Mazatlan", "America/Belize"])

    def test_bare_city_segment_still_no_split(self):
        anchors = {"oslo": "Europe/Oslo",
                   "belize": "America/Belize"}
        self.assertEqual(
            honesty.multi_anchor_zones(
                "oslo alongside wobble city",
                anchors, {}, {}, {}, {}),
            [])

    def test_airport_code_and_local_tail(self):
        anchors = {"yeg": "America/Edmonton"}
        self.assertEqual(
            honesty.exact_zone("yeg airport", anchors, {}),
            "America/Edmonton")
        self.assertTrue(honesty.local_time_tail(
            "what time is it devon watchtower keeper"))


if __name__ == "__main__":
    unittest.main()
