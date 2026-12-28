import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app

class SystemOrgans(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        app.brain_gateway = lambda: ""
        self.s = app.auth_action("register", "organs_user", "password123", "")["session"]
    def test_recurring_schedule_fires_once_per_slot_and_pauses(self):
        st = app.schedules_action("add", self.s, text="drink water", cadence="daily", at="09:00")
        self.assertEqual(len(st["schedules"]), 1)
        sid = st["schedules"][0]["id"]
        # force due in past local slot, tick fires + creates notification, second tick no refire same day
        home = app.load_home()
        for me in home["scopes"].values():
            for r in me.get("schedules", []): r["next_due"] = "2020-01-01 09:00"
        app.save_home(home)
        self.assertGreaterEqual(app.background_tick(), 1)
        st = app.personal_state(self.s)
        self.assertTrue(any("drink water" in n.get("body","") for n in st["notifications"]))
        fired1 = st["schedules"][0]["fires"]
        app.background_tick()
        self.assertEqual(app.personal_state(self.s)["schedules"][0]["fires"], fired1)
        st = app.schedules_action("pause", self.s, schedule_id=sid)
        self.assertFalse(st["schedules"][0]["active"])
    def test_schedule_nl_and_validation(self):
        r = app.chat("every weekday at 7am remind me to stretch", self.s)
        self.assertIn("stretch", r["reply"].lower())
        self.assertEqual(len(app.personal_state(self.s)["schedules"]), 1)
        with self.assertRaises(ValueError):
            app.schedules_action("add", self.s, text="x", cadence="hourly-ish", at="99:99")
    def test_goals_progress_checkin_streak(self):
        st = app.goals_action("add", self.s, text="Ship Devon", target=10, unit="releases")
        gid = st["goals"][0]["id"]
        st = app.goals_action("progress", self.s, goal_id=gid, amount=3)
        self.assertEqual(st["goals"][0]["progress"], 3)
        self.assertEqual(st["goals"][0]["pct"], 30)
        st = app.goals_action("checkin", self.s, goal_id=gid, text="shipped grid")
        self.assertEqual(st["goals"][0]["streak"], 1)
        r = app.chat("my goals", self.s)
        self.assertIn("Ship Devon", r["reply"])
    def test_calendar_event_ics_export(self):
        st = app.calendar_action("add", self.s, text="Demo day", start="2027-01-01 10:00", end="2027-01-01 11:00", place="Online")
        self.assertEqual(len(st["events"]), 1)
        ics = app.calendar_action("ics", self.s)["ics"]
        self.assertIn("BEGIN:VCALENDAR", ics); self.assertIn("SUMMARY:Demo day", ics)
        self.assertIn("DTSTART:20270101T100000", ics)
        r = app.chat("add event: Team call tomorrow 3pm", self.s)
        self.assertIn("Team call", r["reply"])
    def test_import_restores_export_without_secrets_or_other_user(self):
        app.chat("remember that my favourite colour is violet", self.s)
        exp = app.export_data(self.s)
        s2 = app.auth_action("register", "organs_two", "password123", "")["session"]
        # poison export with secret-shaped fact + push subs
        exp["home"]["facts"].append({"text": "api_key = hunter2secretvalue", "t": "", "source": "taught"})
        exp["home"]["push_subs"] = [{"endpoint": "https://evil.example/x"}]
        st = app.import_data(s2, exp, mode="merge")
        facts = " ".join(st["facts"])
        self.assertIn("violet", facts); self.assertNotIn("hunter2", facts)
        self.assertEqual(st["push_subs"], 0)
        with self.assertRaises(ValueError):
            app.import_data(s2, {"nope": 1})
    def test_activity_log_records_organs(self):
        app.goals_action("add", self.s, text="Win", target=1)
        st = app.personal_state(self.s)
        self.assertTrue(any(a["kind"] == "goal" for a in st["activity"]))
if __name__ == "__main__":
    unittest.main()
