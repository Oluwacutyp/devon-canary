import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

KEY = "cron-key-0123456789abcdef0123456789"
class Automation(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        os.environ.pop("DEVON_AUTOMATION", None)
        os.environ.pop("DEVON_AUTOMATION_KEY", None)
    def tearDown(self):
        os.environ.pop("DEVON_AUTOMATION", None)
        os.environ.pop("DEVON_AUTOMATION_KEY", None)
    def configure(self):
        os.environ["DEVON_AUTOMATION"] = "1"
        os.environ["DEVON_AUTOMATION_KEY"] = KEY
    def test_unconfigured_fail_closed_named(self):
        code, d = app.automation_wake_api(KEY, "nonce-12345678")
        self.assertEqual(code, 503); self.assertEqual(d["error"], "automation_not_configured")
        os.environ["DEVON_AUTOMATION"] = "1"; os.environ["DEVON_AUTOMATION_KEY"] = "short"
        self.assertEqual(app.automation_wake_api("short", "nonce-12345678")[0], 503)
        pf = app.personal_state()["proof"]
        self.assertIn("proactive_automation_not_configured", pf["blockers"])
        self.assertFalse(pf["demo_ready"])
    def test_wrong_key_guest_and_nonce_refused(self):
        self.configure()
        self.assertEqual(app.automation_wake_api("wrong-key-0123456789", "nonce-12345678")[0], 401)
        self.assertEqual(app.automation_wake_api(KEY, "nonce-12345678", session="guestx")[1]["error"], "automation_owner_only")
        self.assertEqual(app.automation_wake_api(KEY, "x")[1]["error"], "automation_nonce_required")
        self.assertEqual(app.automation_wake_api(KEY, "bad nonce!!")[0], 400)
    def test_wake_receipt_replay_rate_and_blocker(self):
        self.configure()
        app.chat("add task: owner morning", "", app.OWNER_KEY or "x") if app.OWNER_KEY else None
        code, d = app.automation_wake_api(KEY, "cron-2026-12-28-am")
        self.assertEqual(code, 200); self.assertFalse(d["replayed"])
        self.assertEqual(d["wake_receipt"]["action"], "proactive.wake")
        self.assertTrue(d["automation"]["recorded_signed_receipt"])
        self.assertTrue(d["automation"]["fresh_within_36h"])
        self.assertNotIn("proactive_automation_not_configured", d["blockers"])
        self.assertNotIn("proactive_automation_not_recorded", d["blockers"])
        self.assertIn("brain_not_live", d["blockers"])  # still honest
        self.assertFalse(d["demo_ready"])
        code2, d2 = app.automation_wake_api(KEY, "cron-2026-12-28-am")
        self.assertEqual(code2, 200); self.assertTrue(d2["replayed"])
        self.assertEqual(d2["wake_receipt_seq"], d["wake_receipt"]["seq"])
        self.assertEqual(app.automation_wake_api(KEY, "cron-other-nonce1")[0], 429)
        home = app.load_home(); day = home["scopes"]["owner"]["day"]
        self.assertEqual(day["automation_wakes"], 1)
        self.assertNotIn(KEY, str(d) + str(day))
    def test_planted_last_source_earns_nothing(self):
        self.configure()
        sid = app.chat("my name is Ada")["state"]["session"]
        home = app.load_home(); scope = list(home["scopes"])[0]
        home["scopes"][scope]["day"].update(
            {"last_source": "automation", "last_automation_seq": 99,
             "last_automation_at": 9999999999, "automation_wakes": 5})
        app.save_home(home)
        pf = app.personal_state(sid)["proof"]
        self.assertFalse(pf["automation"]["recorded_signed_receipt"])
        # guest proof: configured but no signed receipt in own scope
        self.assertIn("proactive_automation_not_recorded", pf["blockers"])
    def test_brain_contract_never_live(self):
        pf = app.personal_state()["proof"]
        self.assertFalse(pf["brain"]["live"])
        c = pf["brain"]["contract"]
        self.assertEqual(c["version"], "brain-seam-contract-v1")
        for must in ("provider_receipt_fresh_call", "spend_cap_enforced",
                     "write_confirm_before_execute",
                     "standing_rule_guard_applies"):
            self.assertIn(must, c["must_prove"])
        self.assertIn("brain_not_live", pf["blockers"])
    def test_secret_key_never_stored_or_echoed(self):
        self.configure()
        r = app.chat(f"remember that my key is {KEY}")
        self.assertNotIn(KEY, r["reply"] + str(r["state"]))
if __name__ == "__main__":
    unittest.main()

class BreakerAutomation(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        os.environ["DEVON_AUTOMATION"] = "1"
        os.environ["DEVON_AUTOMATION_KEY"] = KEY
        app._auto_failures.clear()
    def tearDown(self):
        os.environ.pop("DEVON_AUTOMATION", None)
        os.environ.pop("DEVON_AUTOMATION_KEY", None)
        app._auto_failures.clear()
    def test_planted_epoch_and_nonce_earn_nothing(self):
        code, d = app.automation_wake_api(KEY, "cron-real-nonce01")
        self.assertEqual(code, 200)
        home = app.load_home(); day = home["scopes"]["owner"]["day"]
        # age the signed receipt by planting epoch: freshness must
        # follow signed wake_at, not unsigned last_automation_at
        day["last_automation_at"] = 1
        app.save_home(home)
        pf = app.personal_state("", app.OWNER_KEY)["proof"] if app.OWNER_KEY else None
        surf = app._automation_surface(app._sanitize_me(
            app.load_home()["scopes"]["owner"], "owner"))
        self.assertTrue(surf["fresh_within_36h"])
        # planted nonce with no signed receipt is not a replay
        home = app.load_home(); day = home["scopes"]["owner"]["day"]
        day["automation_nonces"].append(
            {"h": app.h("cron-poison-01"), "seq": 99})
        # clear rate window via signed receipt ageing is impossible;
        # planted replay must not return 200 replayed seq 99
        app.save_home(home)
        code2, d2 = app.automation_wake_api(KEY, "cron-poison-01")
        self.assertNotEqual((code2, d2.get("wake_receipt_seq")), (200, 99))
    def test_junk_day_secret_not_echoed(self):
        sid = app.chat("my name is Ada")["state"]["session"]
        home = app.load_home(); scope = list(home["scopes"])[0]
        home["scopes"][scope]["day"].update(
            {"last_wake": KEY,
             "snapshot": {"next_move": KEY, "open_tasks": "X" * 5000,
                          "evil": KEY}})
        app.save_home(home)
        st = app.personal_state(sid)
        self.assertNotIn(KEY, str(st["today"]))
    def test_weak_key_and_falsy_session_and_throttle(self):
        os.environ["DEVON_AUTOMATION_KEY"] = "a" * 32
        self.assertEqual(app.automation_wake_api("a" * 32, "nonce-12345678")[0], 503)
        os.environ["DEVON_AUTOMATION_KEY"] = KEY
        for sess in (0, False, [], {}):
            self.assertEqual(
                app.automation_wake_api(KEY, "nonce-12345678", session=sess)[1]["error"],
                "automation_owner_only")
        codes = [app.automation_wake_api("wrong-" + str(i), "nonce-12345678")[0]
                 for i in range(12)]
        self.assertIn(429, codes)
    def test_cron_response_no_owner_content(self):
        code, d = app.automation_wake_api(KEY, "cron-content-01")
        self.assertEqual(code, 200)
        self.assertNotIn("next_move", d); self.assertNotIn("changed", d)
        self.assertIn("changed_count", d)
