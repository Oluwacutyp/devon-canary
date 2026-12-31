"""merlin-challenge24: _CORE58/_MULTI59 deleted; honesty-v29.

Generic fix (first parity 211/219 -> 219/219, no entries
re-added): reach/terrace/lowland/rim/prairie are descriptive
segment boundaries like shore/plain/coast/... (multi split,
qualified exact endings, wrapper preempt). Tests pin generic
behaviour on synthetic registries, not deleted phrases.
"""
import unittest

import honesty


class Boundaries24(unittest.TestCase):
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

    def test_reach_terrace_pair(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan harbour reach wobbled "
                "beside oslo oslo norway river terrace"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_lowland_rim_pair(self):
        self.assertEqual(
            self.zones(
                "blantyre blantyre malawi river lowland paired "
                "with vancouver vancouver canada canyon rim"),
            ["Africa/Blantyre", "America/Vancouver"])

    def test_prairie_shore_pair(self):
        self.assertEqual(
            self.zones(
                "kabul kabul afghanistan river prairie versus "
                "amman amman jordan harbour shore"),
            ["Asia/Kabul", "Asia/Amman"])

    def test_single_reach_no_multi(self):
        self.assertEqual(
            self.zones("kabul kabul afghanistan harbour reach"), [])

    def test_qualified_reach_key_exact_only(self):
        qual = {"kabul afghanistan harbour reach": "Asia/Kabul"}
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan harbour reach", qual),
            "Asia/Kabul")
        self.assertEqual(
            honesty.qualified_zone(
                "kabul afghanistan harbour reach canada", qual), "")

    def test_qualified_prairie_key_exact_only(self):
        qual = {"oslo norway river prairie": "Europe/Oslo"}
        self.assertEqual(
            honesty.qualified_zone("oslo norway river prairie", qual),
            "Europe/Oslo")
        self.assertEqual(
            honesty.qualified_zone(
                "oslo norway river prairie canada", qual), "")


if __name__ == "__main__":
    unittest.main()
