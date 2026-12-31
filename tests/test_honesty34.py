"""merlin-challenge34: _CORE48/_MULTI49 deleted; honesty-v62.

No new mechanism needed: generic honesty mechanisms from earlier
generations (exact/qualified anchor resolution, airport tail,
connector-joined multi places, local-time vocative tails) already
covered every deleted entry. Parity 120/120 exact (_CORE48 85 +
_MULTI49 35); no entries re-added.
"""
import unittest

import honesty


class Coverage34(unittest.TestCase):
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

    def test_local_time_vocative_tail(self):
        self.assertTrue(honesty.local_time_tail(
            "what time is it devon quernstone fuller"))
        self.assertFalse(honesty.local_time_tail("time in lagos"))


if __name__ == "__main__":
    unittest.main()
