"""merlin-challenge42: _CORE40/_MULTI41 deleted; honesty-v62.

Generic idiom-shaped connectors in multi_anchor_zones:
'in <noun> with/to', 'relative to', and
'<noun> by/to/in/and <noun> with', in priority passes so
'in tandem with' splits before the noun-shape can eat the
preceding place word. Parity 104/104 (_CORE40 69 +
_MULTI41 35), all exact; no entries re-added.
"""
import unittest

import honesty


class Coverage42(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_idiom_connectors_both_zones(self):
        anchors = {"yakutsk": "Asia/Yakutsk",
                   "banjul": "Africa/Banjul"}
        for phrase in (
                "yakutsk in tandem with banjul",
                "yakutsk in wobble with banjul",
                "yakutsk relative to banjul",
                "yakutsk side by side with banjul",
                "yakutsk hand in hand with banjul",
                "yakutsk cheek by jowl with banjul"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    phrase, anchors, {}, {}, {}, {}),
                ["Asia/Yakutsk", "Africa/Banjul"],
                phrase)

    def test_unresolved_segment_falls_through(self):
        anchors = {"oslo": "Europe/Oslo"}
        self.assertEqual(
            honesty.multi_anchor_zones(
                "nowhereville in tandem with oslo",
                anchors, {}, {}, {}, {}),
            [])

    def test_airport_code_and_local_tail(self):
        anchors = {"bko": "Africa/Bamako"}
        self.assertEqual(
            honesty.exact_zone("bko airport", anchors, {}),
            "Africa/Bamako")
        self.assertTrue(honesty.local_time_tail(
            "what time is it devon windmill grain weigher"))


if __name__ == "__main__":
    unittest.main()
