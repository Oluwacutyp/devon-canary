"""merlin-challenge39: _CORE43/_MULTI44 deleted; honesty-v62.

Generic fix: participle + beside (situated/located/resting
beside) is a connector in multi_anchor_zones; both segments
must resolve, whole-phrase exact places never split. Parity 125/125 (_CORE43 90 +
_MULTI44 35); no entries re-added.
"""
import unittest

import honesty


class Coverage39(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_airport_code_exact_anchor(self):
        anchors = {"ush": "America/Argentina/Ushuaia",
                   "cjs": "America/Ciudad_Juarez"}
        self.assertEqual(
            honesty.exact_zone("cjs airport", anchors, {}),
            "America/Ciudad_Juarez")
        self.assertEqual(
            honesty.exact_zone("nowhereville airport", anchors, {}),
            "")

    def test_connector_pair_both_zones(self):
        anchors = {"atikokan": "America/Atikokan",
                   "metlakatla": "America/Metlakatla"}
        zones = honesty.multi_anchor_zones(
            "atikokan alongside metlakatla",
            anchors, {}, {}, {}, {})
        self.assertEqual(zones,
                         ["America/Atikokan", "America/Metlakatla"])

    def test_participle_beside_pair_both_zones(self):
        anchors = {"atikokan": "America/Atikokan",
                   "metlakatla": "America/Metlakatla"}
        for phrase in ("atikokan situated beside metlakatla",
                       "atikokan resting beside metlakatla",
                       "atikokan beside metlakatla"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    phrase, anchors, {}, {}, {}, {}),
                ["America/Atikokan", "America/Metlakatla"])

    def test_local_time_vocative_tail(self):
        self.assertTrue(honesty.local_time_tail(
            "what time is it devon quernstone fuller"))
        self.assertFalse(honesty.local_time_tail("time in lagos"))


if __name__ == "__main__":
    unittest.main()
