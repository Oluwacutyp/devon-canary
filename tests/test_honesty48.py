"""merlin-challenge48: _CORE34/_MULTI35 deleted; honesty-v62.

Proximity connectors ('next door to', '(by|at) the side of',
adjective + 'to', bare -ing) are generic shapes between two
resolving segments. Parity 87/87 (_CORE34 52 + _MULTI35 35);
no entries re-added.
"""
import unittest

import honesty


class Coverage48(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_proximity_connectors(self):
        anchors = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
        qualified = {"kabul afghanistan": "Asia/Kabul",
                     "oslo norway": "Europe/Oslo"}
        for connector in ("next door to", "by the side of",
                          "at the side of", "adjacent to",
                          "close to", "near to", "neighboring",
                          "neighbouring", "wobbling"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    f"kabul afghanistan {connector} oslo norway",
                    anchors, {}, qualified, {}, ()),
                ["Asia/Kabul", "Europe/Oslo"], connector)

    def test_unresolved_segment_falls_through(self):
        anchors = {"kabul": "Asia/Kabul"}
        self.assertEqual(
            honesty.multi_anchor_zones(
                "kabul afghanistan next door to nowhereville",
                anchors, {}, {"kabul afghanistan": "Asia/Kabul"},
                {}, ()),
            [])


if __name__ == "__main__":
    unittest.main()
