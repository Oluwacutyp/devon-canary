"""merlin-challenge49: _CORE33/_MULTI34 deleted; honesty-v62.

No new mechanism needed: first parity exact. Earlier generic
mechanisms cover this generation (airport-code places via
exact_zone airport-tail, connector-joined descriptive pairs via
multi_anchor_zones, local-time vocative tails via
local_time_tail). Parity 106/106 (_CORE33 71 + _MULTI34 35);
no entries re-added.
"""
import unittest

import honesty


class Coverage49(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_connector_pair_generic(self):
        anchors = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
        qualified = {"kabul afghanistan": "Asia/Kabul",
                     "oslo norway": "Europe/Oslo"}
        for connector in ("beside", "next to", "alongside",
                          "in tandem with", "paired up with",
                          "wobbled beside"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    f"kabul afghanistan {connector} oslo norway",
                    anchors, {}, qualified, {}, ()),
                ["Asia/Kabul", "Europe/Oslo"], connector)

    def test_unresolved_segment_falls_through(self):
        self.assertEqual(
            honesty.multi_anchor_zones(
                "kabul afghanistan beside nowhereville",
                {"kabul": "Asia/Kabul"}, {},
                {"kabul afghanistan": "Asia/Kabul"}, {}, ()),
            [])


if __name__ == "__main__":
    unittest.main()
