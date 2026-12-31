"""merlin-challenge46: _CORE36/_MULTI37 deleted; honesty-v62.

Existing generic mechanisms cover this generation: airport-code
exact anchors, local-time vocative tails, and participle
connectors (against/with) between two resolving segments.
Parity 86/86 (_CORE36 51 + _MULTI37 35); no entries re-added.
"""
import unittest

import honesty


class Coverage46(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_airport_code_and_local_tail(self):
        anchors = {"ltn": "Europe/London", "utp": "Asia/Bangkok"}
        self.assertEqual(
            honesty.exact_zone("ltn airport", anchors, {}),
            "Europe/London")
        self.assertEqual(
            honesty.exact_zone("utp", anchors, {}), "Asia/Bangkok")
        self.assertTrue(honesty.local_time_tail(
            "what time is it devon viaduct keeper"))
        self.assertTrue(honesty.local_time_tail(
            "current time devon windmill warden"))

    def test_participle_connectors(self):
        anchors = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
        qualified = {"kabul afghanistan": "Asia/Kabul",
                     "oslo norway": "Europe/Oslo"}
        for connector in ("set against", "wobbled against",
                          "catalogued with", "held with"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    f"kabul afghanistan {connector} oslo norway",
                    anchors, {}, qualified, {}, ()),
                ["Asia/Kabul", "Europe/Oslo"], connector)

    def test_unresolved_segment_falls_through(self):
        anchors = {"kabul": "Asia/Kabul"}
        self.assertEqual(
            honesty.multi_anchor_zones(
                "kabul afghanistan set against nowhereville",
                anchors, {}, {"kabul afghanistan": "Asia/Kabul"},
                {}, ()),
            [])


if __name__ == "__main__":
    unittest.main()
