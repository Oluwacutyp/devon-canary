import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app, motion

class Fix24(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
    def test_game_state_survives_sanitize(self):
        me = app._blank(); me["game"] = {"xp": 5, "orb_last": {"bin": 3},
                                         "mines_last": {"outcome": "cashout"}}
        out = app._sanitize_me(me)
        self.assertEqual(out["game"]["orb_last"]["bin"], 3)
        self.assertEqual(out["game"]["mines_last"]["outcome"], "cashout")
    def test_automation_status_keys_always_present(self):
        st = app.automation_status()
        for k in ("configured", "cron_recorded", "first_wake_owed",
                  "recorded_signed_receipt", "fresh_within_36h", "blocker"):
            self.assertIn(k, st)
    def test_show_proof_includes_latest_receipt(self):
        d = app.chat("Do my day: plan my tomorrow around deep work")
        sid = d["state"]["session"]; receipt = d["job"]["receipt"]
        d = app.chat("show proof", sid)
        self.assertIn(receipt, d["reply"])
        self.assertIn("Verify", d["reply"]); self.assertIn("Artifacts", d["reply"])
    def test_motion_public_codes_kept(self):
        for raw in ("error code is 500", "status code is 301",
                    "swift code is DEUTDEFF", "icao code is EGLL",
                    "hs code is 8471.30", "catalogue code is BWV 846",
                    "agaric ring surveyed on the village green",
                    "bearer <redacted> museum exhibit label drafted"):
            self.assertEqual(raw, motion._clean(raw), raw)
    def test_motion_feather_value_redacted(self):
        self.assertNotIn("feather", motion._clean(
            "password is to tell the truth feather-like"))
        self.assertNotIn("feather", motion._clean(
            "feather-like works for the password"))
        # bare secret code still redacts
        self.assertNotIn("280 941", motion._clean("code is 280 941"))

if __name__ == "__main__":
    unittest.main()
