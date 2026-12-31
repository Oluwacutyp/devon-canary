"""Merlin-challenge9: _CORE73/_MULTI74 deleted; generic honesty
mechanisms plus exact qualified plain-boundary keys. Unseen phrases
only -- no deleted-table entries copied here."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app, honesty

class DeletedGenerationShapes(unittest.TestCase):
    def reply(self, q):
        return app._time_reply({}, "Africa/Lagos", q)
    def test_exact_qualified_plain_key(self):
        qualified = {"wibbleton wobble river invented plain":
                     "Europe/Oslo"}
        self.assertEqual(
            honesty.qualified_zone(
                "wibbleton wobble river invented plain airport",
                qualified),
            "Europe/Oslo")
        # Wrong tail / non-exact descriptive key never matches.
        self.assertEqual(
            honesty.qualified_zone(
                "wibbleton wobble river invented plain canada",
                qualified), "")
        self.assertEqual(
            honesty.qualified_zone(
                "wibbleton invented plain", qualified), "")
    def test_plain_and_shore_segments_novel_connector(self):
        r = self.reply(
            "time in kabul kabul afghanistan gardens plain wobbled "
            "beside oslo oslo norway fjord shore")
        self.assertIn("Asia/Kabul.", r)
        self.assertIn("Europe/Oslo.", r)
    def test_descriptive_shore_pair_novel_connector(self):
        r = self.reply(
            "time in blantyre blantyre malawi soche shore "
            "inventedconnector vancouver vancouver canada stanley shore")
        self.assertIn("Africa/Blantyre.", r)
        self.assertIn("America/Vancouver.", r)
    def test_ambiguous_and_unknown_unchanged(self):
        self.assertIn("ambiguous",
                      self.reply("time in the cambridge area"))
        self.assertIn("don't recognise",
                      self.reply("time in nowhereville"))
    def test_accented_and_local_tail(self):
        self.assertIn("Europe/Dublin.", self.reply("time in dún laoghaire"))
        self.assertTrue(honesty.local_time_tail(
            "current time devon wibble wobble"))

if __name__ == "__main__":
    unittest.main()
