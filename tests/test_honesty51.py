"""merlin-challenge51: _CORE31/_MULTI32 deleted; honesty-v62.

Accompaniment connectors are generic shapes: adverb + 'with'
('concurrently with', 'jointly with'), 'along with', and
'at the <word> <word> as' ('at the same time as') split in a
priority pass so plain 'with'/'as' cannot leave a dangling
segment. Both segments must resolve; whole-phrase exact places
never split; unresolved segments fall through.
Parity 103/103 (_CORE31 68 + _MULTI32 35); no entries re-added.
"""
import unittest

import honesty


class Coverage51(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_accompaniment_connector_generic(self):
        anchors = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
        qualified = {"kabul afghanistan": "Asia/Kabul",
                     "oslo norway": "Europe/Oslo"}
        for connector in ("concurrently with", "jointly with",
                          "wobbly with", "along with",
                          "at the same time as",
                          "at the wobble wobble as"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    f"kabul afghanistan {connector} oslo norway",
                    anchors, {}, qualified, {}, ()),
                ["Asia/Kabul", "Europe/Oslo"], connector)

    def test_unresolved_segment_falls_through(self):
        self.assertEqual(
            honesty.multi_anchor_zones(
                "kabul afghanistan along with nowhereville",
                {"kabul": "Asia/Kabul"}, {},
                {"kabul afghanistan": "Asia/Kabul"}, {}, ()),
            [])


if __name__ == "__main__":
    unittest.main()
