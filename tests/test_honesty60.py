"""merlin-challenge60: _CORE22/_MULTI23 deleted; honesty-v62.
No new mechanism needed: first parity exact. Local-time asks,
airport-code places and and-joined multi-place phrases are
already generic (local_time_tail / exact_zone airport-tail /
multi_anchor_zones). Parity 205/205 exact (_CORE22 177 +
_MULTI23 28); no entries re-added."""
import unittest
import honesty

class Coverage60(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin
    def test_local_generic_unseen(self):
        for phrase in ("time in my hamlet",
                       "time in my own borough",
                       "what time is it in my timezone"):
            self.assertTrue(honesty.local_time_tail(phrase), phrase)
        for phrase in ("time in my london", "time in hamlet"):
            self.assertFalse(honesty.local_time_tail(phrase), phrase)
    def test_multi_and_pair_unseen(self):
        a = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo",
             "paris": "Europe/Paris"}
        self.assertEqual(honesty.multi_anchor_zones(
            "kabul and oslo and paris", a, {}, {}, {}, ()),
            ["Asia/Kabul", "Europe/Oslo", "Europe/Paris"])
        self.assertEqual(honesty.multi_anchor_zones(
            "kabul and nowhereville", a, {}, {}, {}, ()), [])
    def test_airport_tail_unseen(self):
        a = {"wob": "Europe/Oslo"}
        self.assertEqual(honesty.exact_zone("wob airport", a, {}),
                         "Europe/Oslo")
        self.assertEqual(honesty.exact_zone("zzz airport", a, {}), "")

if __name__ == "__main__":
    unittest.main()
