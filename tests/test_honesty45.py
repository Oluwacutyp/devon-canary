"""merlin-challenge45: _CORE37/_MULTI38 deleted; honesty-v62.

Spelled-out multiword qualifier abbreviates to its initials
in the qualified registry ('anchorage united states' ->
'anchorage us'); a wrong spelled qualifier has no initials
key and derives nothing. Parity 95/95 (_CORE37 60 +
_MULTI38 35); no entries re-added.
"""
import unittest

import honesty


class Coverage45(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_spelled_qualifier_initials(self):
        qualified = {"anchorage us": "America/Anchorage",
                     "cambridge uk": "Europe/London",
                     "dubai uae": "Asia/Dubai"}
        self.assertEqual(
            honesty.exact_zone(
                "anchorage united states", {}, qualified),
            "America/Anchorage")
        self.assertEqual(
            honesty.exact_zone(
                "cambridge united kingdom", {}, qualified),
            "Europe/London")
        self.assertEqual(
            honesty.exact_zone(
                "dubai united arab emirates", {}, qualified),
            "Asia/Dubai")

    def test_wrong_spelled_qualifier_derives_nothing(self):
        qualified = {"anchorage us": "America/Anchorage",
                     "london uk": "Europe/London"}
        self.assertEqual(
            honesty.exact_zone(
                "anchorage united kingdom", {}, qualified), "")
        self.assertEqual(
            honesty.exact_zone(
                "london united states", {}, qualified), "")
        self.assertEqual(
            honesty.exact_zone(
                "nowhereville united states", {}, qualified), "")

    def test_airport_code_and_local_tail(self):
        anchors = {"yeg": "America/Edmonton"}
        self.assertEqual(
            honesty.exact_zone("yeg airport", anchors, {}),
            "America/Edmonton")
        self.assertTrue(honesty.local_time_tail(
            "what time is it devon watchtower keeper"))


if __name__ == "__main__":
    unittest.main()
