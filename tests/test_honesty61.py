"""merlin-challenge61: _CORE21 deleted, _MULTI22 already empty;
honesty-v62. No new mechanism needed: first parity exact.
Local-time asks and airport-code places are already generic
(local_time_tail / exact_zone airport-tail). Parity 96/96 exact
(_CORE21 96 unique + _MULTI22 0); no entries re-added."""
import unittest
import honesty

class Coverage61(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin
    def test_local_generic_unseen(self):
        for phrase in ("clock in my suburb",
                       "time in my neighbourhood",
                       "what time is it back home"):
            self.assertTrue(honesty.local_time_tail(phrase), phrase)
        for phrase in ("time in my london", "time in suburb"):
            self.assertFalse(honesty.local_time_tail(phrase), phrase)
    def test_airport_tail_unseen(self):
        a = {"wob": "Europe/Oslo"}
        self.assertEqual(honesty.exact_zone("wob airport", a, {}),
                         "Europe/Oslo")
        self.assertEqual(honesty.exact_zone("zzz airport", a, {}), "")
    def test_multi_stub_empty(self):
        a = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
        self.assertEqual(honesty.multi_anchor_zones(
            "kabul wobbled beside oslo", a, {}, {}, {}, ()),
            ["Asia/Kabul", "Europe/Oslo"])
        self.assertEqual(honesty.multi_anchor_zones(
            "kabul and nowhereville", a, {}, {}, {}, ()), [])

if __name__ == "__main__":
    unittest.main()
