"""merlin-challenge63: _CORE19 deleted, _MULTI20 already empty;
honesty-v62. Generic fixes: temporal-adverb place ask
('time rn in accra') resolves the place, and a bare token
naming its own Etc/* zone ('zulu' -> UTC) is a designator
time ask, not local time. Parity 31/31 exact; no entries
re-added."""
import unittest
import honesty


class Coverage63(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_temporal_adverb_place(self):
        self.assertEqual(
            honesty.temporal_adverb_place("time rn in accra"),
            "accra")
        self.assertEqual(
            honesty.temporal_adverb_place(
                "what time is it currently in oslo"), "oslo")
        self.assertEqual(
            honesty.temporal_adverb_place(
                "time right now at kabul"), "kabul")
        # Non-temporal word derives nothing.
        self.assertIsNone(
            honesty.temporal_adverb_place("time wobbly in accra"))
        self.assertIsNone(
            honesty.temporal_adverb_place("time in accra"))

    def test_bare_designator_zone(self):
        a = {"wobble": "Etc/Wobble", "zulu": "Etc/Zulu",
             "utc": "Etc/UTC", "gmt": "Etc/GMT",
             "gmt+3": "Etc/GMT+3", "halley": "Etc/GMT+3",
             "accra": "Africa/Accra"}
        self.assertEqual(
            honesty.bare_designator_zone("wobble", a), "Etc/Wobble")
        self.assertEqual(
            honesty.bare_designator_zone("zulu", a), "UTC")
        self.assertEqual(
            honesty.bare_designator_zone("utc", a), "UTC")
        self.assertEqual(
            honesty.bare_designator_zone("gmt", a), "GMT")
        self.assertEqual(
            honesty.bare_designator_zone("gmt+3", a), "Etc/GMT+3")
        # Bare place whose zone is Etc/* never matches.
        self.assertEqual(honesty.bare_designator_zone("halley", a), "")
        self.assertEqual(honesty.bare_designator_zone("accra", a), "")
        self.assertEqual(
            honesty.bare_designator_zone("zulu time", a), "")

    def test_multi_stub_empty(self):
        a = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
        self.assertEqual(honesty.multi_anchor_zones(
            "kabul wobbled beside oslo", a, {}, {}, {}, ()),
            ["Asia/Kabul", "Europe/Oslo"])
        self.assertEqual(honesty.multi_anchor_zones(
            "kabul and nowhereville", a, {}, {}, {}, ()), [])


if __name__ == "__main__":
    unittest.main()
