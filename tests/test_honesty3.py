"""Merlin-challenge3: _CORE79/_MULTI80 deleted; generic honesty
covers descriptive shore/airport places, trailing-country tails,
accented places, local tails, and multi-segment phrases.
Unseen phrases only -- no deleted-table entries copied here."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import honesty


class DescriptiveShore(unittest.TestCase):
    ANCHORS = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo",
               "lagos": "Africa/Lagos"}
    QUAL = {"kabul afghanistan": "Asia/Kabul",
            "oslo norway": "Europe/Oslo",
            "lagos nigeria": "Africa/Lagos"}

    def zone(self, place):
        return honesty.anchor_zone(place, self.ANCHORS, {},
                                   self.QUAL, {}, set())

    def test_shore_airport_descriptive(self):
        self.assertEqual(
            self.zone("kabul river gardens afghanistan shore airport"),
            "Asia/Kabul")

    def test_trailing_country_after_shore(self):
        self.assertEqual(
            self.zone("oslo oslo norway fjord shore norway"),
            "Europe/Oslo")

    def test_wrong_country_tail_refused(self):
        # Real app passes its country-qualifier registry; a foreign
        # country tail conflicts with the anchor's home qualifier.
        self.assertEqual(
            honesty.anchor_zone(
                "kabul kabul afghanistan shore norway",
                self.ANCHORS, {}, self.QUAL, {},
                {"afghanistan", "norway"}), "")


class AccentedAndLocal(unittest.TestCase):
    def test_latvian_style_fold(self):
        qual = {"grobina": "Europe/Riga", "dzukste": "Europe/Riga"}
        self.assertEqual(honesty.fold("grobiņa"), "grobina")
        self.assertEqual(
            honesty.exact_zone("džūkste", {}, qual), "Europe/Riga")

    def test_current_local_prefixes(self):
        for q in ("current time devon some garble",
                  "local time devon some garble",
                  "time here devon some garble",
                  "time now devon some garble"):
            self.assertTrue(honesty.local_time_tail(q), q)

    def test_place_ask_not_local(self):
        self.assertFalse(honesty.local_time_tail("current time in kabul"))


class MultiSegment3(unittest.TestCase):
    ANCHORS = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
    QUAL = {"kabul afghanistan": "Asia/Kabul",
            "oslo norway": "Europe/Oslo"}

    def test_invented_connector_pair(self):
        self.assertEqual(
            honesty.multi_anchor_zones(
                "kabul kabul afghanistan gardens shore "
                "zanzibared beside oslo oslo norway fjord shore",
                self.ANCHORS, {}, self.QUAL, {}, set()),
            ["Asia/Kabul", "Europe/Oslo"])


if __name__ == "__main__":
    unittest.main()
