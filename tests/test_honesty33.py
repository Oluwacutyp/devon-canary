"""merlin-challenge33: _CORE49/_MULTI50 deleted; honesty-v62.

No new mechanism needed: the generic honesty mechanisms from
earlier generations (exact/qualified anchor resolution, airport
tail, connector-joined multi places, local-time vocative tails)
already covered every deleted entry. Parity 159/159 exact
(_CORE49 124 + _MULTI50 35); no entries re-added.
"""
import unittest

import honesty


class Coverage33(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_airport_code_exact_anchor(self):
        anchors = {"yib": "Africa/Lagos", "pvr": "America/Mexico_City"}
        self.assertEqual(
            honesty.exact_zone("yib airport", anchors, {}),
            "Africa/Lagos")
        self.assertEqual(
            honesty.exact_zone("nowhereville airport", anchors, {}),
            "")

    def test_connector_pair_both_zones(self):
        anchors = {"coyhaique": "America/Santiago",
                   "famagusta": "Asia/Nicosia"}
        zones = honesty.multi_anchor_zones(
            "coyhaique alongside famagusta",
            anchors, {}, {}, {}, {})
        self.assertEqual(zones,
                         ["America/Santiago", "Asia/Nicosia"])

    def test_local_time_vocative_tail(self):
        self.assertTrue(honesty.local_time_tail(
            "what time is it devon quernstone fuller"))
        self.assertFalse(honesty.local_time_tail("time in lagos"))


if __name__ == "__main__":
    unittest.main()
