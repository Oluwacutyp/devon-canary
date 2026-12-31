"""merlin-challenge41: _CORE41/_MULTI42 deleted; honesty-v62.

No new mechanism needed: airport-code places via exact_zone
airport-tail, connector-joined pairs via multi_anchor_zones,
local-time vocative tails via local_time_tail. Parity 103/103
(_CORE41 68 + _MULTI42 35), all exact; no entries re-added.
"""
import unittest

import honesty


class Coverage41(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_airport_code_exact_anchor(self):
        anchors = {"ubn": "Asia/Ulaanbaatar"}
        self.assertEqual(
            honesty.exact_zone("ubn airport", anchors, {}),
            "Asia/Ulaanbaatar")
        self.assertEqual(
            honesty.exact_zone("nowhereville airport", anchors, {}),
            "")

    def test_connector_pair_both_zones(self):
        anchors = {"irkutsk": "Asia/Irkutsk",
                   "regina": "America/Regina"}
        for phrase in (
                "irkutsk paired with regina",
                "irkutsk matched against regina",
                "irkutsk placed beside regina",
                "irkutsk aligned with regina"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    phrase, anchors, {}, {}, {}, {}),
                ["Asia/Irkutsk", "America/Regina"],
                phrase)

    def test_local_time_vocative_tail(self):
        self.assertTrue(honesty.local_time_tail(
            "what time is it devon windmill grain weigher"))
        self.assertFalse(honesty.local_time_tail("time in lagos"))


if __name__ == "__main__":
    unittest.main()
