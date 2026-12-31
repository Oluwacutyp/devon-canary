"""Merlin-challenge8: _CORE74/_MULTI75 deleted; generic honesty
mechanisms plus plain landform segment boundaries and county-name
scenery handling. Unseen phrases only -- no deleted-table entries
copied here."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app, honesty

class DeletedGenerationShapes(unittest.TestCase):
    def reply(self, q):
        return app._time_reply({}, "Africa/Lagos", q)
    def test_plain_and_shore_segments_novel_connector(self):
        r = self.reply(
            "time in kabul kabul afghanistan gardens plain wobbled "
            "beside oslo oslo norway fjord shore")
        self.assertIn("Asia/Kabul.", r)
        self.assertIn("Europe/Oslo.", r)
    def test_plain_and_plain_segments(self):
        r = self.reply(
            "time in kabul kabul afghanistan gardens plain "
            "inventedconnector oslo oslo norway fjord plain")
        self.assertIn("Asia/Kabul.", r)
        self.assertIn("Europe/Oslo.", r)
    def test_county_name_is_scenery_not_anchor(self):
        anchors = {"vevay": "America/Indiana/Vevay",
                   "switzerland": "Europe/Zurich"}
        qualified = {"vevay indiana switzerland county indiana":
                     "America/Indiana/Vevay"}
        zone = honesty.anchor_zone(
            "vevay indiana switzerland switzerland county indiana "
            "town vevay switzerland county indiana river shore",
            anchors, {}, qualified, {}, ())
        self.assertEqual(zone, "America/Indiana/Vevay")
    def test_ambiguous_and_unknown_unchanged(self):
        self.assertIn("ambiguous",
                      self.reply("time in the cambridge area"))
        self.assertIn("don't recognise",
                      self.reply("time in nowhereville"))
    def test_accented_and_local_tail(self):
        self.assertIn("Europe/Riga.", self.reply("time in grobiņa"))
        self.assertTrue(honesty.local_time_tail(
            "current time devon wibble wobble"))

if __name__ == "__main__":
    unittest.main()
