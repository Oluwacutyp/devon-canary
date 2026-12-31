"""merlin-challenge52: _CORE30/_MULTI31 deleted; honesty-v62.

Additive connectors are generic shapes: 'and' + adverb
('and additionally') and adverb/'together' + 'alongside'
('together alongside') split in a priority pass so plain
'and'/'alongside' cannot leave a dangling adverb segment.
Both segments must resolve; whole-phrase exact places
never split; unresolved segments fall through.
Parity 112/112 (_CORE30 77 + _MULTI31 35); no entries re-added.
"""
import unittest

import honesty


class Coverage52(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_additive_connector_generic(self):
        anchors = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
        qualified = {"kabul afghanistan": "Asia/Kabul",
                     "oslo norway": "Europe/Oslo"}
        for connector in ("and additionally", "and wobbly",
                          "together alongside",
                          "wobbly alongside"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    f"kabul afghanistan {connector} oslo norway",
                    anchors, {}, qualified, {}, ()),
                ["Asia/Kabul", "Europe/Oslo"], connector)

    def test_unresolved_segment_falls_through(self):
        self.assertEqual(
            honesty.multi_anchor_zones(
                "kabul afghanistan and additionally nowhereville",
                {"kabul": "Asia/Kabul"}, {},
                {"kabul afghanistan": "Asia/Kabul"}, {}, ()),
            [])


if __name__ == "__main__":
    unittest.main()
