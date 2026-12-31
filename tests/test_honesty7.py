"""Merlin-challenge7: _CORE75/_MULTI76 deleted; generic honesty
mechanisms plus specific-zone country-tail cleanup. Unseen phrases
only -- no deleted-table entries copied here."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app, honesty

class DeletedGenerationShapes(unittest.TestCase):
    def reply(self, q):
        return app._time_reply({}, "Africa/Lagos", q)
    def test_specific_zone_drops_country_ambiguity_tail(self):
        r = self.reply(
            "time in sao paulo sao paulo brazil town sao paulo "
            "plain brazil")
        self.assertIn("America/Sao_Paulo.", r)
        self.assertNotIn("ambiguous", r)
    def test_bare_country_still_asks(self):
        self.assertIn("ambiguous", self.reply("time in brazil"))
    def test_wrong_tail_still_not_specific(self):
        self.assertIn("ambiguous", self.reply("time in lagos canada"))
    def test_multi_segment_novel_connector(self):
        r = self.reply(
            "time in kabul kabul afghanistan gardens shore wobbled "
            "beside oslo oslo norway fjord shore")
        self.assertIn("Asia/Kabul.", r)
        self.assertIn("Europe/Oslo.", r)
    def test_accented_and_local_tail(self):
        self.assertIn("Europe/Dublin.",
                      self.reply("time in dún laoghaire"))
        self.assertTrue(honesty.local_time_tail(
            "current time devon wibble wobble"))

if __name__ == "__main__":
    unittest.main()
