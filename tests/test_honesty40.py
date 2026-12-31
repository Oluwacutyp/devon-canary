"""merlin-challenge40: _CORE42/_MULTI43 deleted; honesty-v62.

Generic fixes: participle (+up/together) + beside/alongside/
by/with/against is a connector in multi_anchor_zones (woven
together with, counterbalanced by, lined up beside); exact
anchor + country tail proven by qualified keys ending
'<anchor> <country>' same zone; mle zone name corrected to
Indian/Maldives. Parity 111/111 (_CORE42 76 + _MULTI43 35);
no entries re-added.
"""
import unittest

import honesty


class Coverage40(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_participle_connectors_both_zones(self):
        anchors = {"atikokan": "America/Atikokan",
                   "metlakatla": "America/Metlakatla"}
        for phrase in (
                "atikokan counterbalanced by metlakatla",
                "atikokan woven together with metlakatla",
                "atikokan lined up beside metlakatla",
                "atikokan matched alongside metlakatla",
                "atikokan shouldered against metlakatla",
                "atikokan melded with metlakatla"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    phrase, anchors, {}, {}, {}, {}),
                ["America/Atikokan", "America/Metlakatla"],
                phrase)

    def test_exact_anchor_country_tail_proven(self):
        anchors = {"irkutsk": "Asia/Irkutsk"}
        qualified = {"kirovsky irkutsk russia": "Asia/Irkutsk"}
        self.assertEqual(
            honesty.exact_zone("irkutsk russia", anchors, qualified),
            "Asia/Irkutsk")
        # Wrong country: no proving key, never resolves here.
        self.assertEqual(
            honesty.exact_zone("irkutsk canada", anchors, qualified),
            "")

    def test_airport_code_exact_anchor(self):
        anchors = {"mle": "Indian/Maldives"}
        self.assertEqual(
            honesty.exact_zone("mle airport", anchors, {}),
            "Indian/Maldives")
        self.assertEqual(
            honesty.exact_zone("nowhereville airport", anchors, {}),
            "")

    def test_local_time_vocative_tail(self):
        self.assertTrue(honesty.local_time_tail(
            "what time is it devon windmill grain weigher"))
        self.assertFalse(honesty.local_time_tail("time in lagos"))


if __name__ == "__main__":
    unittest.main()
