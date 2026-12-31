"""merlin-challenge17: _CORE65/_MULTI66 deleted; honesty-v29.

No new mechanism was needed: the challenge1-16 generic mechanisms
(anchor_zone/qualified_zone descriptive resolution,
multi_anchor_zones segment splitting whatever connector joins
them, exact_zone diacritic folding, local_time_tail) already
cover this generation at 225/225 exact parity over every deleted
entry. These tests pin the generic behaviour on synthetic
registries, not the deleted phrases.
"""
import unittest

import honesty


class CoveredAsIs(unittest.TestCase):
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

    def test_pair_invented_connector(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan gardens shore wobbled "
                "beside oslo oslo norway fjord shore"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_pair_other_anchors(self):
        self.assertEqual(
            self.zones(
                "blantyre blantyre malawi soche shore "
                "inventedconnector vancouver vancouver canada "
                "stanley shore"),
            ["Africa/Blantyre", "America/Vancouver"])

    def test_single_segment_no_multi(self):
        self.assertEqual(
            self.zones("kabul kabul afghanistan gardens shore"), [])

    def test_accented_exact_fold(self):
        self.assertEqual(
            honesty.exact_zone("dún laoghaire",
                               {"dun laoghaire": "Europe/Dublin"}, {}),
            "Europe/Dublin")

    def test_unknown_refuses(self):
        self.assertEqual(
            honesty.exact_zone("nowhereville", self.ANCHORS,
                               self.QUAL), "")


if __name__ == "__main__":
    unittest.main()
