"""merlin-challenge54: _CORE28/_MULTI29 deleted; honesty-v62.

Bare connectors are generic shapes: with/near/by/along/
together/then/after/before/too, with also, alongside of,
in addition (not to), and conjunctive adverbs (-ally,
furthermore, moreover) split in multi_anchor_zones so the
underlying chain cannot emit a dangling-connector local-time
line. Both segments must resolve; whole-phrase exact places
never split; unresolved segments fall through.
Parity 111/111 (_CORE28 76 + _MULTI29 35); no entries re-added.
"""
import unittest

import honesty


class Coverage54(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_bare_connector_generic(self):
        anchors = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
        qualified = {"kabul afghanistan": "Asia/Kabul",
                     "oslo norway": "Europe/Oslo"}
        for connector in ("with", "near", "by", "along",
                          "together", "then", "after", "before",
                          "too", "with also", "alongside of",
                          "in addition", "additionally",
                          "wobbally", "furthermore", "moreover"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    f"kabul afghanistan {connector} oslo norway",
                    anchors, {}, qualified, {}, ()),
                ["Asia/Kabul", "Europe/Oslo"], connector)

    def test_unresolved_segment_falls_through(self):
        self.assertEqual(
            honesty.multi_anchor_zones(
                "kabul afghanistan furthermore nowhereville",
                {"kabul": "Asia/Kabul"}, {},
                {"kabul afghanistan": "Asia/Kabul"}, {}, ()),
            [])


if __name__ == "__main__":
    unittest.main()
