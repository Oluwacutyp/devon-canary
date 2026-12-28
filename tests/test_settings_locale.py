import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix=".json"))
import app

class Locale(unittest.TestCase):
    def test_catalog_real_lists(self):
        c = app.locale_catalog()
        self.assertGreaterEqual(len(c["countries"]), 90)
        self.assertGreaterEqual(len(c["languages"]), 50)
        self.assertGreaterEqual(len(c["timezones"]), 300)
        ng = next(x for x in c["countries"] if x["code"] == "NG")
        self.assertEqual(ng["currency"], "NGN"); self.assertIn("Ekiti", ng["states"])
        self.assertIn("Africa/Lagos", c["timezones"])
        self.assertTrue(any(l["code"] == "yo" for l in c["languages"]))
    def test_detect_ip_and_browser_fallback(self):
        d = app.detect_locale("8.8.8.8", {"timezone": "Africa/Lagos", "language": "en-NG"},
                              fetcher=lambda ip: {"country_code": "NG", "country_name": "Nigeria",
                                "region": "Ekiti", "city": "Ikere-Ekiti", "timezone": "Africa/Lagos",
                                "currency": "NGN", "languages": "en,yo"})
        self.assertEqual((d["country"], d["state"], d["city"], d["source"]), ("NG", "Ekiti", "Ikere-Ekiti", "ip"))
        d2 = app.detect_locale("127.0.0.1", {"timezone": "Africa/Lagos", "language": "yo-NG"}, fetcher=lambda ip: {})
        self.assertEqual(d2["source"], "browser"); self.assertEqual(d2["timezone"], "Africa/Lagos")
    def test_settings_persist_validate_apply(self):
        st = app.settings_action("update", "", "", {"theme": "light", "units": "imperial",
            "date_format": "mdy", "time_format": "12h", "week_start": "sunday", "suggestions": False},
            {"name": "Ada", "country": "NG", "state": "Ekiti", "city": "Ikere-Ekiti",
             "timezone": "Africa/Lagos", "language": "yo", "currency": "NGN", "pronouns": "she/her"})
        self.assertEqual(st["identity"]["country"], "NG"); self.assertEqual(st["settings"]["units"], "imperial")
        with self.assertRaises(ValueError):
            app.settings_action("update", "", "", {}, {"country": "XX"})
        with self.assertRaises(ValueError):
            app.settings_action("update", "", "", {}, {"language": "klingon!!"})
        with self.assertRaises(ValueError):
            app.settings_action("update", "", "", {"units": "parsecs"}, {})
    def test_ui_selects_and_detect(self):
        for token in ('id="set-country"', 'id="set-state"', 'id="set-lang"', 'id="set-tz"',
                      'id="detect-locale"', "/api/locale", "document.documentElement.lang"):
            self.assertIn(token, app.HTML)
if __name__ == "__main__": unittest.main()
