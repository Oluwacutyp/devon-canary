"""merlin-challenge58: _CORE24/_MULTI25 deleted; honesty-v62.
Route/list connectors, tz-prefix zone24, place-city unique
qualifier, primary anchor (<=1 rival) are generic; many-rival
and named-candidate ambiguity still asks. Parity 175/175 exact
(_CORE24 130 + _MULTI25 45); no entries re-added."""
import unittest
import honesty

class Coverage58(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin
    def test_route_list(self):
        a = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo",
             "paris": "Europe/Paris"}
        for phrase, want in (
                ("either kabul or oslo or paris",
                 ["Asia/Kabul", "Europe/Oslo", "Europe/Paris"]),
                ("between kabul and oslo",
                 ["Asia/Kabul", "Europe/Oslo"]),
                ("from kabul to oslo to paris",
                 ["Asia/Kabul", "Europe/Oslo", "Europe/Paris"]),
                ("from kabul to kabul", ["Asia/Kabul"]),
                ("from kabul to nowhereville", [])):
            self.assertEqual(honesty.multi_anchor_zones(
                phrase, a, {}, {}, {}, ()), want, phrase)
        self.assertEqual(honesty.multi_anchor_zones(
            "either london or kabul",
            dict(a, london="Europe/London"),
            {"london": "spans multiple time zones"}, {}, {}, ()), [])
    def test_tz_prefix_and_city(self):
        q = {"utc london zone24": "Europe/London",
             "san salvador el salvador city": "America/El_Salvador"}
        self.assertEqual(honesty.exact_zone("utc london", {}, q),
                         "Europe/London")
        self.assertEqual(honesty.exact_zone("xyz london", {}, q), "")
        self.assertEqual(
            honesty.exact_zone("san salvador city", {}, q),
            "America/El_Salvador")
        q["san salvador elsewhere city"] = "America/Bogota"
        self.assertEqual(
            honesty.exact_zone("san salvador city", {}, q), "")
    def test_primary_anchor(self):
        a = {"venice": "Europe/Rome", "london": "Europe/London",
             "cambridge": "Europe/London"}
        amb = {"venice": "spans multiple time zones",
               "london": "spans multiple time zones",
               "cambridge": "Cambridge, England or Massachusetts"}
        q = {"venice italy": "Europe/Rome",
             "venice florida": "America/New_York",
             "london uk": "Europe/London",
             "london ontario": "America/Toronto",
             "london kentucky": "America/New_York"}
        self.assertEqual(honesty.primary_zone("venice", a, amb, q),
                         "Europe/Rome")
        for p in ("london", "cambridge", "nowhereville"):
            self.assertEqual(honesty.primary_zone(p, a, amb, q), "", p)

if __name__ == "__main__":
    unittest.main()
