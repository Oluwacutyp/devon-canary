"""merlin-challenge23: _CORE59/_MULTI60 deleted; honesty-v29.

Generic fixes (first parity 234/243 -> 243/243, no entries
re-added): mouth/peninsula/bank/hills/gorge are descriptive
segment boundaries like shore/plain/coast/... (multi split,
qualified exact endings, wrapper preempt), and a landform
compound segment ('... lagoon coastal plain',
'... peninsula shore') merges a segment with a following
scenery-only segment (<=2 words, no anchor). Tests pin generic
behaviour on synthetic registries, not deleted phrases.
"""
import unittest

import honesty


class Boundaries23(unittest.TestCase):
    ANCHORS = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo",
               "blantyre": "Africa/Blantyre",
               "vancouver": "America/Vancouver",
               "amman": "Asia/Amman"}
    QUAL = {"kabul afghanistan": "Asia/Kabul",
            "oslo norway": "Europe/Oslo",
            "blantyre malawi": "Africa/Blantyre",
            "vancouver canada": "America/Vancouver",
            "amman jordan": "Asia/Amman"}
    COUNTRIES = {"afghanistan", "norway", "malawi", "canada",
                 "jordan"}

    def zones(self, place):
        return honesty.multi_anchor_zones(
            place, self.ANCHORS, {}, self.QUAL, {}, self.COUNTRIES)

    def test_version(self):
        self.assertTrue(honesty.VERSION.startswith("honesty-v"),honesty.VERSION);self.assertGreaterEqual(int(honesty.VERSION.rsplit("-v",1)[1]),29,honesty.VERSION)

    def test_mouth_gorge_pair(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan river mouth wobbled "
                "beside oslo oslo norway river gorge"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_peninsula_coast_pair(self):
        self.assertEqual(
            self.zones(
                "blantyre blantyre malawi cap peninsula paired "
                "with vancouver vancouver canada border coast"),
            ["Africa/Blantyre", "America/Vancouver"])

    def test_bank_hills_pair(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan river bank versus "
                "amman amman jordan plateau hills"),
            ["Asia/Kabul", "Asia/Amman"])

    def test_lagoon_coastal_plain_compound(self):
        # Internal lagoon boundary must not truncate the segment
        # before its 'coastal plain' scenery tail.
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan lagoon coastal plain "
                "next to oslo oslo norway river mouth"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_peninsula_shore_compound(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan peninsula shore versus "
                "oslo oslo norway lagoon coastal plain"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_single_mouth_no_multi(self):
        self.assertEqual(
            self.zones("kabul kabul afghanistan river mouth"), [])

    def test_qualified_mouth_key_exact_only(self):
        qual = {"kabul afghanistan river mouth": "Asia/Kabul"}
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan river mouth", qual),
            "Asia/Kabul")
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan river mouth canada", qual), "")


if __name__ == "__main__":
    unittest.main()
