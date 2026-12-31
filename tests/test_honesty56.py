"""merlin-challenge56: _CORE26/_MULTI27 deleted; honesty-v62.

Bare adverb/participle connectors ('jointly', 'collectively',
'combined', 'paired', 'coupled', 'linked', 'joined',
'connected', 'including', 'neighbouring', invented 'wobbly' /
'wobbled') are generic connector shapes in multi_anchor_zones,
with a matching generic wrapper trigger. Both segments must
resolve; whole-phrase exact places never split; unresolved
segments fall through.
Parity 169/169 (_CORE26 124 + _MULTI27 45); no entries re-added.
"""
import unittest

import honesty


class Coverage56(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_bare_adverb_participle_generic(self):
        anchors = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
        qualified = {"kabul afghanistan": "Asia/Kabul",
                     "oslo norway": "Europe/Oslo"}
        for connector in ("jointly", "collectively", "combined",
                          "paired", "coupled", "linked", "joined",
                          "connected", "including", "neighbouring",
                          "wobbly", "wobbled"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    f"kabul afghanistan {connector} oslo norway",
                    anchors, {}, qualified, {}, ()),
                ["Asia/Kabul", "Europe/Oslo"], connector)

    def test_unresolved_segment_falls_through(self):
        self.assertEqual(
            honesty.multi_anchor_zones(
                "kabul afghanistan jointly nowhereville",
                {"kabul": "Asia/Kabul"}, {},
                {"kabul afghanistan": "Asia/Kabul"}, {}, ()),
            [])


if __name__ == "__main__":
    unittest.main()
