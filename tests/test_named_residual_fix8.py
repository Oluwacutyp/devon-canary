import os, sys, tempfile, unittest
os.environ.setdefault("DEVON_MOCK", "1")
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix=".json"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class Fix8(unittest.TestCase):
    def test_heading_only_page_text_not_empty(self):
        p = app._parse_page("https://example.com/",
                            "<title>T</title><h1>fetch hello</h1>")
        self.assertIn("fetch hello", p["text"])
    def test_body_text_not_duplicated_with_headings(self):
        p = app._parse_page("https://example.com/",
                            "<h1>Head</h1><p>body words here</p>")
        self.assertIn("body words", p["text"])
        self.assertNotIn("Head", p["text"])
    def test_fetch_caps_honest_supported(self):
        old = os.environ.get("DEVON_BROWSER_ENGINE")
        os.environ["DEVON_BROWSER_ENGINE"] = "fetch"
        try:
            st = app.browser_status()
        finally:
            if old is None: os.environ.pop("DEVON_BROWSER_ENGINE", None)
            else: os.environ["DEVON_BROWSER_ENGINE"] = old
        for cap in ("navigate", "click", "type", "tabs", "extract",
                    "confirm-gate", "captcha-handoff", "forms"):
            self.assertIn(cap, st["capabilities"])
        for cap in ("download", "wait"):
            self.assertIn(cap, st["capabilities"])
    def test_common_purpose_label_not_reserved(self):
        for w in ("travel", "tuition", "rent", "transport", "housing"):
            self.assertNotIn(w, app._FACET_RESERVED, w)
        for w in ("prize", "voucher", "coupon", "award", "bursary"):
            self.assertIn(w, app._FACET_RESERVED, w)
    def test_bursary_travel_lifecycle(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        sid = app.chat("my name is Ada")["state"]["session"]
        r = app.chat("bursary travel 2000", sid)
        self.assertEqual(r["tool"], "doors34.bursary")
        r = app.chat("received bursary travel 2000", sid)
        self.assertIn("Fully in", r["reply"])
        r = app.chat("forget received bursary travel", sid)
        self.assertEqual(r["tool"], "doors34.forget")

if __name__ == "__main__":
    unittest.main()
