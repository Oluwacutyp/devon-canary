"""merlin-challenge50: _CORE32/_MULTI33 deleted; honesty-v62.

Comparison connectors are generic shapes: 'as against' and
'(in|by) <noun> with/to' ('by comparison with') split in a
priority pass so plain 'against'/'with' cannot leave a dangling
preposition segment. Both segments must resolve; whole-phrase
exact places never split; unresolved segments fall through.
Parity 97/97 (_CORE32 62 + _MULTI33 35); no entries re-added.
"""
import unittest

import honesty


class Coverage50(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_comparison_connector_generic(self):
        anchors = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
        qualified = {"kabul afghanistan": "Asia/Kabul",
                     "oslo norway": "Europe/Oslo"}
        for connector in ("as against", "by comparison with",
                          "in comparison with", "by wobble with",
                          "in wobble to"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    f"kabul afghanistan {connector} oslo norway",
                    anchors, {}, qualified, {}, ()),
                ["Asia/Kabul", "Europe/Oslo"], connector)

    def test_unresolved_segment_falls_through(self):
        self.assertEqual(
            honesty.multi_anchor_zones(
                "kabul afghanistan as against nowhereville",
                {"kabul": "Asia/Kabul"}, {},
                {"kabul afghanistan": "Asia/Kabul"}, {}, ()),
            [])


if __name__ == "__main__":
    unittest.main()
