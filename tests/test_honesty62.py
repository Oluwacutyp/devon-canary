"""merlin-challenge62: _CORE20 deleted, _MULTI21 already empty;
honesty-v62. Generic fixes: airport code that is also a
registry abbreviation prefix resolves via the dominant
prefix city ('ist airport' -> Istanbul; no abbreviation
keys, 'lon airport', derives nothing), and a time-source
ask ('gps time', 'satellite clock') is local, not a place.
Parity 224/224 exact; no entries re-added."""
import unittest
import honesty


class Coverage62(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_airport_abbrev_prefix_dominant_city(self):
        a = {"wobble": "Europe/Oslo", "woburn": "Asia/Kabul"}
        q = {"wob india": "Asia/Kolkata",
             "wob ireland": "Europe/Dublin",
             "wob mumbai": "Asia/Kolkata",
             "wobble x": "Europe/Oslo", "wobble y": "Europe/Oslo",
             "wobble z": "Europe/Oslo", "wobble w": "Europe/Oslo",
             "woburn x": "Asia/Kabul"}
        self.assertEqual(
            honesty.exact_zone("wob airport", a, q), "Europe/Oslo")
        # No abbreviation-prefix keys: derives nothing.
        q2 = {k: v for k, v in q.items()
              if not k.startswith("wob ")}
        self.assertEqual(honesty.exact_zone("wob airport", a, q2), "")
        # Unknown code still refuses.
        self.assertEqual(honesty.exact_zone("zzz airport", a, q), "")

    def test_time_source_local(self):
        for phrase in ("gps time", "satellite clock", "ntp time",
                       "atomic clock"):
            self.assertTrue(honesty.local_time_tail(phrase), phrase)
        for phrase in ("kgl time", "wobble time"):
            self.assertFalse(honesty.local_time_tail(phrase), phrase)

    def test_multi_stub_empty(self):
        a = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
        self.assertEqual(honesty.multi_anchor_zones(
            "kabul wobbled beside oslo", a, {}, {}, {}, ()),
            ["Asia/Kabul", "Europe/Oslo"])
        self.assertEqual(honesty.multi_anchor_zones(
            "kabul and nowhereville", a, {}, {}, {}, ()), [])


if __name__ == "__main__":
    unittest.main()
