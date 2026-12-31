"""merlin-challenge47: _CORE35/_MULTI36 deleted; honesty-v62.

Participle + from/to, '<word> from' and plain 'besides' are
generic connectors between two resolving segments.
Parity 81/81 (_CORE35 46 + _MULTI36 35); no entries re-added.
"""
import unittest

import honesty


class Coverage47(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_from_to_besides_connectors(self):
        anchors = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
        qualified = {"kabul afghanistan": "Asia/Kabul",
                     "oslo norway": "Europe/Oslo"}
        for connector in ("differentiated from", "wobbled from",
                          "apart from", "aside from",
                          "coupled to", "wobbled to", "besides"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    f"kabul afghanistan {connector} oslo norway",
                    anchors, {}, qualified, {}, ()),
                ["Asia/Kabul", "Europe/Oslo"], connector)

    def test_unresolved_segment_falls_through(self):
        anchors = {"kabul": "Asia/Kabul"}
        self.assertEqual(
            honesty.multi_anchor_zones(
                "kabul afghanistan coupled to nowhereville",
                anchors, {}, {"kabul afghanistan": "Asia/Kabul"},
                {}, ()),
            [])


if __name__ == "__main__":
    unittest.main()
