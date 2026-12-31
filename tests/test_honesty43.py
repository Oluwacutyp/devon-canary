"""merlin-challenge43: _CORE39/_MULTI40 deleted; honesty-v62.

Irregular participles ('set against', 'bound with',
'sewn with') end in -t/-d/-n, not -ed/-en; the participle
connector shape in multi_anchor_zones covers those endings.
Parity 94/94 (_CORE39 59 + _MULTI40 35), all exact; no
entries re-added.
"""
import unittest

import honesty


class Coverage43(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_irregular_participle_connectors_both_zones(self):
        anchors = {"ouagadougou": "Africa/Ouagadougou",
                   "bujumbura": "Africa/Bujumbura"}
        for phrase in (
                "ouagadougou set against bujumbura",
                "ouagadougou bound with bujumbura",
                "ouagadougou sewn with bujumbura",
                "ouagadougou held with bujumbura",
                "ouagadougou kept against bujumbura"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    phrase, anchors, {}, {}, {}, {}),
                ["Africa/Ouagadougou", "Africa/Bujumbura"],
                phrase)

    def test_unresolved_segment_falls_through(self):
        anchors = {"oslo": "Europe/Oslo"}
        self.assertEqual(
            honesty.multi_anchor_zones(
                "nowhereville set against oslo",
                anchors, {}, {}, {}, {}),
            [])

    def test_airport_code_and_local_tail(self):
        anchors = {"yeg": "America/Edmonton"}
        self.assertEqual(
            honesty.exact_zone("yeg airport", anchors, {}),
            "America/Edmonton")
        self.assertTrue(honesty.local_time_tail(
            "what time is it devon watchtower keeper"))


if __name__ == "__main__":
    unittest.main()
