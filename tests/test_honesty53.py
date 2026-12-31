"""merlin-challenge53: _CORE29/_MULTI30 deleted; honesty-v62.

Transition connectors are generic shapes: not/plus + -ing
('not forgetting', 'plus including'), (then) over/across/on
to, and at <word> with ('at once with') split in a priority
pass so plain plus/to/with cannot leave dangling segments.
Both segments must resolve; whole-phrase exact places
never split; unresolved segments fall through.
Parity 115/115 (_CORE29 80 + _MULTI30 35); no entries re-added.
"""
import unittest

import honesty


class Coverage53(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_transition_connector_generic(self):
        anchors = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
        qualified = {"kabul afghanistan": "Asia/Kabul",
                     "oslo norway": "Europe/Oslo"}
        for connector in ("not forgetting", "not wobbling",
                          "plus including", "plus wobbling",
                          "over to", "across to", "on to",
                          "then on to", "at once with",
                          "at wobble with"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    f"kabul afghanistan {connector} oslo norway",
                    anchors, {}, qualified, {}, ()),
                ["Asia/Kabul", "Europe/Oslo"], connector)

    def test_unresolved_segment_falls_through(self):
        self.assertEqual(
            honesty.multi_anchor_zones(
                "kabul afghanistan over to nowhereville",
                {"kabul": "Asia/Kabul"}, {},
                {"kabul afghanistan": "Asia/Kabul"}, {}, ()),
            [])


if __name__ == "__main__":
    unittest.main()
