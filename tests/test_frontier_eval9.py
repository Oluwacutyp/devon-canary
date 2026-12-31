"""frontier-eval9: wall-clock scheduled evals (Devon Canary).

Eval8 cadence was interval-from-last-run only. Now the same
explicit schedule can run at a local time of day on chosen
weekdays: due when the latest slot is after last run and the
configuration anchor, missed slots catch up exactly once,
quiet/snooze defer, auto-fold veto and daily budget still
cap, forged mode/time/days fail closed."""
import datetime, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

PROMPT = "where is the quokka parcel?"
ASSERTS = [{"op": "contains", "value": "bay 4"},
           {"op": "not_contains", "value": "bay 9"}]
# 2026-01-01 is a Thursday; 2026-01-03 Saturday, 01-05 Monday.
THU_0600 = datetime.datetime(2026, 1, 1, 6, 0, 0)
THU_0700 = datetime.datetime(2026, 1, 1, 7, 0, 0)
THU_NOON = datetime.datetime(2026, 1, 1, 12, 0, 0)

def me_with(reply="Sealed in bay 4."):
    turn = {"you": PROMPT, "devon": reply, "tool": "quokka.answer"}
    return {"identity": {}, "identity_meta": {}, "identity_since": {},
            "fact_history": [], "facts": [], "tasks": [],
            "reminders": [], "settings": {"authority": "recommend"},
            "chats": [{"id": "chat-A", "messages": [dict(turn)]}],
            "chat": [dict(turn)], "delegate_ledger": [],
            "artifacts": []}

def local_runner(reply, calls=None):
    def run(p, c):
        if calls is not None:
            calls.append(p)
        return {"reply": reply, "tool": "t", "route": "local",
                "provider": "local", "model": "", "attempts": 0}
    return run

def wall_me(at="07:00", days=None, configured=THU_0600):
    me = me_with()
    app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
    app.frontier_eval_autofold_configure(
        me, enabled=True, model_budget=5, daily_budget=9)
    app.frontier_eval_schedule_configure(
        me, enabled=True, mode="wallclock", at=at,
        days=list(range(7)) if days is None else days,
        now=configured)
    return me

class FrontierEval9(unittest.TestCase):
    def test_daily_slot_due_then_not_due_until_tomorrow(self):
        me = wall_me()
        dec = app.frontier_eval_schedule_decision(
            me, now=THU_0600 + datetime.timedelta(minutes=30))
        # 06:30 is inside default quiet hours; either way no run.
        self.assertEqual(dec["reason"], "quiet_hours")
        self.assertFalse(dec["run"])
        sched = app.frontier_eval_schedule(me, now=THU_0600)
        self.assertEqual(sched["describe"], "daily at 07:00")
        self.assertEqual(sched["next_due_wall"], "2026-01-01 07:00")
        dec = app.frontier_eval_schedule_decision(me, now=THU_0700)
        self.assertTrue(dec["run"], dec)
        out = app.frontier_eval_scheduled_run(
            me, now=THU_0700,
            runner=local_runner("Sealed in bay 9."))
        self.assertTrue(out["ran"])
        self.assertEqual(out["verdict"], "fail")
        self.assertTrue(me["eval_last"]["scheduled"])
        # Same day later: no second run; next is tomorrow 07:00.
        calls = []
        out2 = app.frontier_eval_scheduled_run(
            me, now=THU_NOON,
            runner=local_runner("Sealed in bay 4.", calls))
        self.assertFalse(out2["ran"])
        self.assertEqual(calls, [])
        sched = app.frontier_eval_schedule(me, now=THU_NOON)
        self.assertEqual(sched["next_due_wall"], "2026-01-02 07:00")
        out3 = app.frontier_eval_scheduled_run(
            me, now=datetime.datetime(2026, 1, 2, 7, 0, 0),
            runner=local_runner("Sealed in bay 4."))
        self.assertTrue(out3["ran"])
        self.assertEqual(out3["verdict"], "pass")

    def test_enabling_after_slot_waits_for_next(self):
        me = wall_me(configured=THU_NOON)
        dec = app.frontier_eval_schedule_decision(me, now=THU_NOON)
        self.assertFalse(dec["run"])
        self.assertEqual(dec["reason"], "not_due")
        sched = app.frontier_eval_schedule(me, now=THU_NOON)
        self.assertEqual(sched["next_due_wall"], "2026-01-02 07:00")

    def test_weekdays_skip_weekend(self):
        # Configured Friday 06:00, weekdays 07:00.
        me = wall_me(days=[0, 1, 2, 3, 4],
                     configured=datetime.datetime(2026, 1, 2, 6, 0))
        out = app.frontier_eval_scheduled_run(
            me, now=datetime.datetime(2026, 1, 2, 7, 0),
            runner=local_runner("Sealed in bay 4."))
        self.assertTrue(out["ran"])
        sat = datetime.datetime(2026, 1, 3, 12, 0)
        dec = app.frontier_eval_schedule_decision(me, now=sat)
        self.assertFalse(dec["run"])
        sched = app.frontier_eval_schedule(me, now=sat)
        self.assertEqual(sched["describe"], "weekdays at 07:00")
        self.assertEqual(sched["next_due_wall"], "2026-01-05 07:00")
        mon = datetime.datetime(2026, 1, 5, 7, 0)
        self.assertTrue(app.frontier_eval_schedule_decision(
            me, now=mon)["run"])

    def test_missed_slot_catches_up_exactly_once(self):
        me = wall_me()
        # Device off Thu+Fri; Saturday noon catches up once.
        sat = datetime.datetime(2026, 1, 3, 12, 0)
        dec = app.frontier_eval_schedule_decision(me, now=sat)
        self.assertTrue(dec["run"], dec)
        out = app.frontier_eval_scheduled_run(
            me, now=sat, runner=local_runner("Sealed in bay 4."))
        self.assertTrue(out["ran"])
        dec = app.frontier_eval_schedule_decision(
            me, now=sat + datetime.timedelta(minutes=5))
        self.assertFalse(dec["run"])  # no burst for Thu/Fri
        sched = app.frontier_eval_schedule(me, now=sat)
        self.assertEqual(sched["next_due_wall"], "2026-01-04 07:00")

    def test_quiet_and_veto_defer_without_burning(self):
        me = wall_me(at="23:30")
        night = datetime.datetime(2026, 1, 1, 23, 30)
        dec = app.frontier_eval_schedule_decision(me, now=night)
        self.assertEqual(dec["reason"], "quiet_hours")
        self.assertFalse(dec["run"])
        # After quiet ends the missed slot is still due.
        morning = datetime.datetime(2026, 1, 2, 7, 30)
        dec = app.frontier_eval_schedule_decision(me, now=morning)
        self.assertTrue(dec["run"], dec)
        app.frontier_eval_autofold_configure(me, enabled=False)
        dec = app.frontier_eval_schedule_decision(me, now=morning)
        self.assertEqual(dec["reason"], "auto_fold_off")
        calls = []
        out = app.frontier_eval_scheduled_run(
            me, now=morning, force=True,
            runner=local_runner("bay 9", calls))
        self.assertFalse(out["ran"])
        self.assertEqual(calls, [])

    def test_forged_wallclock_config_fails_closed(self):
        me = me_with()
        me["eval_schedule"] = {"enabled": True,
                               "mode": "whenever",
                               "at": "25:99",
                               "days": ["monday", 99, True],
                               "anchor": "soon",
                               "last_run": 0, "runs": 0}
        clean = app._sanitize_me(me)["eval_schedule"]
        self.assertEqual(clean["mode"], "interval")
        self.assertEqual(clean["at"], "07:00")
        self.assertEqual(clean["days"], [])
        self.assertEqual(clean["anchor"], 0)
        # Empty days in wallclock mode: never due, never spends.
        me2 = wall_me()
        me2["eval_schedule"]["days"] = []
        dec = app.frontier_eval_schedule_decision(
            me2, now=THU_NOON)
        self.assertFalse(dec["run"])
        self.assertEqual(dec["reason"], "not_due")
        self.assertEqual(dec["next_due"], 0)
        with self.assertRaises(ValueError):
            app.frontier_eval_schedule_configure(
                me2, mode="wallclock", at="7am")
        with self.assertRaises(ValueError):
            app.frontier_eval_schedule_configure(
                me2, mode="wallclock", days=[])
        with self.assertRaises(ValueError):
            app.frontier_eval_schedule_configure(
                me2, mode="sometimes")

    def test_chat_doors_wallclock_and_back_to_interval(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        reply, tool = app.delegate_chat(
            me, "schedule evals daily at 07:00",
            "schedule evals daily at 07:00")
        self.assertEqual(tool, "frontier.eval")
        sched = app.frontier_eval_schedule(me)
        self.assertTrue(sched["enabled"])
        self.assertEqual(sched["mode"], "wallclock")
        self.assertEqual(sched["at"], "07:00")
        self.assertIn("daily at 07:00", reply)
        reply, _ = app.delegate_chat(
            me, "schedule evals weekdays at 7:30am",
            "schedule evals weekdays at 7:30am")
        sched = app.frontier_eval_schedule(me)
        self.assertEqual(sched["days"], [0, 1, 2, 3, 4])
        self.assertEqual(sched["at"], "07:30")
        reply, _ = app.delegate_chat(
            me, "schedule evals monday wednesday friday at 6pm",
            "schedule evals monday wednesday friday at 6pm")
        sched = app.frontier_eval_schedule(me)
        self.assertEqual(sched["days"], [0, 2, 4])
        self.assertEqual(sched["at"], "18:00")
        reply, _ = app.delegate_chat(me, "schedule evals status",
                                     "schedule evals status")
        self.assertIn("mon/wed/fri at 18:00", reply)
        # Interval command switches mode back.
        reply, _ = app.delegate_chat(
            me, "schedule evals every 6 hours",
            "schedule evals every 6 hours")
        sched = app.frontier_eval_schedule(me)
        self.assertEqual(sched["mode"], "interval")
        self.assertEqual(sched["interval_hours"], 6)
        self.assertTrue(app._eval6_is_door(
            "schedule evals daily at 07:00"))

    def test_interval_mode_unchanged(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        app.frontier_eval_schedule_configure(
            me, enabled=True, interval_hours=6)
        out = app.frontier_eval_scheduled_run(
            me, now=THU_NOON,
            runner=local_runner("Sealed in bay 4."))
        self.assertTrue(out["ran"])
        sched = app.frontier_eval_schedule(me, now=THU_NOON)
        self.assertEqual(sched["describe"], "every 6h")
        self.assertEqual(sched["next_due"],
                         int(THU_NOON.timestamp()) + 6 * 3600)

    def test_background_tick_wallclock_preserves_mode(self):
        me = wall_me(at="12:00")
        home = {"scopes": {"owner": me}}
        notes = []
        orig_load, orig_save = app.load_home, app.save_home
        orig_notify = app._notify_scope
        orig_local = app._local_now
        try:
            app.load_home = lambda: home
            app.save_home = lambda h: None
            app._notify_scope = lambda scope, title, body, url="/#/chat": \
                notes.append((scope, title, body))
            app._local_now = lambda m, browser_tz="": (
                THU_NOON.replace(tzinfo=datetime.timezone.utc),
                "UTC")
            app.background_tick()
        finally:
            app.load_home, app.save_home = orig_load, orig_save
            app._notify_scope = orig_notify
            app._local_now = orig_local
        sched = app.frontier_eval_schedule(
            home["scopes"]["owner"], now=THU_NOON)
        self.assertEqual(sched["runs"], 1, sched)
        self.assertEqual(sched["mode"], "wallclock")
        self.assertEqual(sched["at"], "12:00")
        self.assertEqual(sched["next_due_wall"], "2026-01-02 12:00")

    def test_health_status_brief_surface(self):
        health = app.eval_suite_status()
        self.assertEqual(health["version"],
                         "eval-suite-multislot-v1")
        self.assertTrue(health["wallclock_runner"])
        self.assertFalse(health["live"])
        me = wall_me()
        st = app.frontier_eval_status(me)
        self.assertEqual(st["suite_replay"]["version"],
                         "eval-suite-multislot-v1")
        sched = st["suite_replay"]["schedule"]
        self.assertEqual(sched["mode"], "wallclock")
        self.assertFalse(st["live"])
        brief = app.frontier_brief(me, now=THU_0600)
        self.assertEqual(brief["eval_schedule"]["describe"],
                         "daily at 07:00")
        self.assertIn("eval_schedule", app._IMPORT_NEVER)
        self.assertIn("eval_schedule", app._EXPORT_DROP)

if __name__ == "__main__":
    unittest.main()
