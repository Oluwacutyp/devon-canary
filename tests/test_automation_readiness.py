import importlib.util, os, pathlib, sys, tempfile, time, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
_spec = importlib.util.spec_from_file_location(
    "automation_readiness",
    pathlib.Path(__file__).resolve().parent.parent
    / "tools" / "automation_readiness.py")
ar = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(ar)
KEY = "cron-key-0123456789abcdef0123456789"


class Spec(unittest.TestCase):
    def test_daily_spec_deterministic_no_secret(self):
        a = ar.cron_spec("https://devon.example.app", daily="07:30",
                         nonce_seed="s1")
        b = ar.cron_spec("https://devon.example.app", daily="07:30",
                         nonce_seed="s1")
        self.assertEqual(a, b)
        self.assertEqual(a["schedule"]["cron"], "30 7 * * *")
        self.assertEqual(a["request"]["url"],
                         "https://devon.example.app/api/automation/wake")
        self.assertEqual(
            a["request"]["headers"]["X-Devon-Automation-Key"],
            "${DEVON_AUTOMATION_KEY}")
        self.assertFalse(a["live"]); self.assertFalse(a["installed"])
        self.assertNotIn(KEY, str(a))

    def test_bad_base_and_schedule_refused(self):
        for base in ("https://u:p@h.example", "http://h.example",
                     "https://h.example/?x=1", "notaurl"):
            with self.assertRaises(ValueError):
                ar.cron_spec(base, daily="07:00")
        with self.assertRaises(ValueError):
            ar.cron_spec("https://h.example", daily="25:00")
        with self.assertRaises(ValueError):
            ar.cron_spec("https://h.example", daily="07:00",
                         every_minutes=360)
        with self.assertRaises(ValueError):
            ar.cron_spec("https://h.example", every_minutes=30)
        s = ar.cron_spec("http://localhost:8080", every_minutes=360)
        self.assertEqual(s["schedule"]["cron"], "0 */6 * * *")


class EnvChecklist(unittest.TestCase):
    def test_names_only_never_echoes_values(self):
        env = {"DEVON_BUILD_SHA": "a" * 40, "DEVON_AUTOMATION": "1",
               "DEVON_AUTOMATION_KEY": KEY, "DEVON_OWNER_KEY": "o",
               "DEVON_RECEIPT_KEY": "r", "DEVON_CANARY": "c"}
        out = ar.check_env(env)
        self.assertTrue(out["ready_to_configure_cron"])
        self.assertFalse(out["cron_recorded"]); self.assertFalse(out["live"])
        self.assertNotIn(KEY, str(out))
        bad = ar.check_env({"DEVON_MOCK": "1",
                            "DEVON_AUTOMATION_KEY": "short"})
        self.assertFalse(bad["ready_to_configure_cron"])


class VerifyWake(unittest.TestCase):
    def payload(self, at=None, seq=7):
        return {"ok": True, "replayed": False,
                "wake_receipt": {"seq": seq, "hash": "abc",
                                 "action": "proactive.wake",
                                 "source": "automation",
                                 "wake_at": at or int(time.time())},
                "automation": {"version": "automation-wake-v1",
                               "recorded_signed_receipt": True,
                               "fresh_within_36h": True,
                               "last_seq": seq},
                "blockers": ["brain_not_live"]}

    def test_fresh_payload_ok_not_live(self):
        out = ar.verify_wake(self.payload(), previous_seq=6)
        self.assertTrue(out["ok"]); self.assertTrue(out["new_wake"])
        self.assertFalse(out["live"])

    def test_stale_manual_blocked_and_seq_refused(self):
        now = int(time.time())
        out = ar.verify_wake(self.payload(at=now - 37 * 3600), now=now)
        self.assertIn("wake_stale_over_36h", out["problems"])
        p = self.payload(); p["wake_receipt"]["source"] = "manual"
        p["blockers"] = ["proactive_automation_not_recorded"]
        out = ar.verify_wake(p, previous_seq=7)
        for x in ("source_not_automation",
                  "automation_blocker_present",
                  "seq_not_after_previous"):
            self.assertIn(x, out["problems"])
        self.assertFalse(ar.verify_wake("junk")["ok"])
        self.assertFalse(ar.verify_wake({})["ok"])

    def test_replay_is_not_new_wake(self):
        p = self.payload(); p["replayed"] = True
        del p["wake_receipt"]
        p["wake_receipt_seq"] = 7
        out = ar.verify_wake(p)
        self.assertTrue(out["ok"]); self.assertFalse(out["new_wake"])


class AppSurface(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE):
            os.remove(app.HOME_FILE)
        os.environ.pop("DEVON_AUTOMATION", None)
        os.environ.pop("DEVON_AUTOMATION_KEY", None)
        app._auto_failures.clear()

    def tearDown(self):
        os.environ.pop("DEVON_AUTOMATION", None)
        os.environ.pop("DEVON_AUTOMATION_KEY", None)

    def test_readiness_checklist_and_chat_door(self):
        r = app.chat("automation status")
        self.assertIn("Automation:", r["reply"])
        self.assertIn("Next hand step", r["reply"])
        self.assertNotIn("cron running", r["reply"])
        au = r["state"]["proof"]["automation"]
        self.assertEqual(au["readiness"]["version"],
                         "automation-readiness-v1")
        self.assertFalse(au["readiness"]["recorded"])
        self.assertEqual(
            au["readiness"]["cron_spec"]["headers"]
            ["X-Devon-Automation-Key"], "${DEVON_AUTOMATION_KEY}")

    def test_wake_payload_verifies_fake_leg(self):
        os.environ["DEVON_AUTOMATION"] = "1"
        os.environ["DEVON_AUTOMATION_KEY"] = KEY
        code, d = app.automation_wake_api(KEY, "cron-readiness-01")
        self.assertEqual(code, 200)
        self.assertEqual(d["wake_receipt"]["source"], "automation")
        self.assertGreater(d["wake_receipt"]["wake_at"], 0)
        out = ar.verify_wake(d)
        self.assertTrue(out["ok"], out)
        self.assertNotIn(KEY, str(d))
        # guest chat scope has no signed automation receipt: named
        r = app.chat("cron checklist")
        self.assertIn("recorded_signed_receipt=False", r["reply"])
        owner = app.personal_state("", app.OWNER_KEY)["proof"] \
            if app.OWNER_KEY else d
        au = owner["automation"]
        self.assertTrue(au["recorded_signed_receipt"])
        self.assertTrue(au["readiness"]["fresh_within_36h"])


if __name__ == "__main__":
    unittest.main()
