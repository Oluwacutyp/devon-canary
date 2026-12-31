"""merlin-challenge57: _CORE25/_MULTI26 deleted; honesty-v62.

Proximity -by adverb connectors ('nearby', invented 'wobbleby')
are generic connector shapes in multi_anchor_zones, with a
matching generic wrapper trigger. Both segments must resolve;
whole-phrase exact places never split; unresolved segments
fall through. The local daypart ask ('time of day', 'hour of
the morning') is a local_time_tail shape, not a place.
Parity 162/162 (_CORE25 118 + _MULTI26 44); no entries re-added.
"""
import unittest

import honesty


class Coverage57(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_nearby_connector_generic(self):
        anchors = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
        qualified = {"kabul afghanistan": "Asia/Kabul",
                     "oslo norway": "Europe/Oslo"}
        for connector in ("nearby", "closeby", "wobbleby"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    f"kabul afghanistan {connector} oslo norway",
                    anchors, {}, qualified, {}, ()),
                ["Asia/Kabul", "Europe/Oslo"], connector)

    def test_unresolved_segment_falls_through(self):
        self.assertEqual(
            honesty.multi_anchor_zones(
                "kabul afghanistan nearby nowhereville",
                {"kabul": "Asia/Kabul"}, {},
                {"kabul afghanistan": "Asia/Kabul"}, {}, ()),
            [])

    def test_local_daypart_ask(self):
        for text in ("time of day", "hour of the day",
                     "time of the morning", "hour of night"):
            self.assertTrue(honesty.local_time_tail(text), text)
        self.assertFalse(honesty.local_time_tail("time in oslo"))


if __name__ == "__main__":
    unittest.main()
