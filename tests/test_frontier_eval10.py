"""frontier-eval10: multiple eval slots per day (Devon Canary).

Eval9 wall-clock schedule allowed one time per chosen day.
Now a chosen day can carry several slots (07:00 and 19:00):
each slot is due independently, missed slots still catch up
exactly once (never a burst), enabling between slots waits
for the next one, and every eval8/9 veto and budget still
caps spend. Forged slot lists sanitise fail-closed."""
import datetime, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

PROMPT = "where is the quokka parcel?"
ASSERTS = [{"op": "contains", "value": "bay 4"},
           {"op": "not_contains", "value": "bay 9"}]
# 2026-01-01 Thursday, 01-02 Friday, 01-03 Saturday, 01-05 Monday.
THU_0600 = datetime.datetime(2026, 1, 1, 6, 0, 0)
THU_0700 = datetime.datetime(2026, 1, 1, 7, 0, 0)
THU_NOON = datetime.datetime(2026, 1, 1, 12, 0, 0)
THU_1900 = datetime.datetime(2026, 1, 1, 19, 0, 0)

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

def multi_me(times=("07:00", "19:00"), days=None,
             configured=THU_0600):
    me = me_with()
    app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
    app.frontier_eval_autofold_configure(
        me, enabled=True, model_budget=5, daily_budget=9)
    app.frontier_eval_schedule_configure(
        me, enabled=True, mode="wallclock", times=list(times),
        days=list(range(7)) if days is None else days,
        now=configured)
    return me

class FrontierEval10(unittest.TestCase):
    def test_two_slots_same_day_both_run(self):
        me = multi_me()
        sched = app.frontier_eval_schedule(me, now=THU_0600)
        self.assertEqual(sched["times"], ["07:00", "19:00"])
        self.assertEqual(sched["at"], "07:00")
        self.assertEqual(sched["describe"],
                         "daily at 07:00 and 19:00")
        self.assertEqual(sched["next_due_wall"],
                         "2026-01-01 07:00")
        out = app.frontier_eval_scheduled_run(
            me, now=THU_0700,
            runner=local_runner("Sealed in bay 9."))
        self.assertTrue(out["ran"], out)
        self.assertEqual(out["verdict"], "fail")
        # Between slots: not due, next is today's second slot.
        calls = []
        out2 = app.frontier_eval_scheduled_run(
            me, now=THU_NOON,
            runner=local_runner("Sealed in bay 4.", calls))
        self.assertFalse(out2["ran"])
        self.assertEqual(calls, [])
        sched = app.frontier_eval_schedule(me, now=THU_NOON)
        self.assertEqual(sched["next_due_wall"],
                         "2026-01-01 19:00")
        # Second slot runs the same day and can clear the fail.
        out3 = app.frontier_eval_scheduled_run(
            me, now=THU_1900,
            runner=local_runner("Sealed in bay 4."))
        self.assertTrue(out3["ran"], out3)
        self.assertEqual(out3["verdict"], "pass")
        sched = app.frontier_eval_schedule(me, now=THU_1900)
        self.assertEqual(sched["runs"], 2)
        self.assertEqual(sched["next_due_wall"],
                         "2026-01-02 07:00")

    def test_enabling_between_slots_waits_for_next(self):
        me = multi_me(configured=THU_NOON)
        dec = app.frontier_eval_schedule_decision(me, now=THU_NOON)
        self.assertFalse(dec["run"])  # 07:00 slot not caught up
        self.assertEqual(dec["reason"], "not_due")
        sched = app.frontier_eval_schedule(me, now=THU_NOON)
        self.assertEqual(sched["next_due_wall"],
                         "2026-01-01 19:00")
        dec = app.frontier_eval_schedule_decision(me, now=THU_1900)
        self.assertTrue(dec["run"], dec)

    def test_missed_slots_catch_up_exactly_once(self):
        me = multi_me()
        # Off Thu+Fri (four slots); Saturday noon catches up once.
        sat = datetime.datetime(2026, 1, 3, 12, 0)
        out = app.frontier_eval_scheduled_run(
            me, now=sat, runner=local_runner("Sealed in bay 4."))
        self.assertTrue(out["ran"], out)
        dec = app.frontier_eval_schedule_decision(
            me, now=sat + datetime.timedelta(minutes=5))
        self.assertFalse(dec["run"])  # no burst per missed slot
        sched = app.frontier_eval_schedule(me, now=sat)
        self.assertEqual(sched["next_due_wall"],
                         "2026-01-03 19:00")

    def test_weekdays_multi_slot_skip_weekend(self):
        me = multi_me(days=[0, 1, 2, 3, 4],
                      configured=datetime.datetime(2026, 1, 2, 6, 0))
        for when in (datetime.datetime(2026, 1, 2, 7, 0),
                     datetime.datetime(2026, 1, 2, 19, 0)):
            out = app.frontier_eval_scheduled_run(
                me, now=when,
                runner=local_runner("Sealed in bay 4."))
            self.assertTrue(out["ran"], (when, out))
        sat = datetime.datetime(2026, 1, 3, 12, 0)
        dec = app.frontier_eval_schedule_decision(me, now=sat)
        self.assertFalse(dec["run"])
        sched = app.frontier_eval_schedule(me, now=sat)
        self.assertEqual(sched["describe"],
                         "weekdays at 07:00 and 19:00")
        self.assertEqual(sched["next_due_wall"],
                         "2026-01-05 07:00")

    def test_quiet_slot_defers_and_merges_catchup(self):
        me = multi_me(times=("07:00", "23:30"))
        out = app.frontier_eval_scheduled_run(
            me, now=THU_0700,
            runner=local_runner("Sealed in bay 4."))
        self.assertTrue(out["ran"], out)
        night = datetime.datetime(2026, 1, 1, 23, 30)
        dec = app.frontier_eval_schedule_decision(me, now=night)
        self.assertEqual(dec["reason"], "quiet_hours")
        self.assertFalse(dec["run"])
        # Morning: missed 23:30 + today's 07:00 catch up once.
        morning = datetime.datetime(2026, 1, 2, 7, 30)
        out = app.frontier_eval_scheduled_run(
            me, now=morning,
            runner=local_runner("Sealed in bay 4."))
        self.assertTrue(out["ran"], out)
        sched = app.frontier_eval_schedule(me, now=morning)
        self.assertEqual(sched["next_due_wall"],
                         "2026-01-02 23:30")

    def test_forged_times_fail_closed(self):
        me = me_with()
        me["eval_schedule"] = {
            "enabled": True, "mode": "wallclock",
            "at": "07:00",
            "times": ["19:00", "bad", "07:00", "19:00", 7,
                      "25:00", "06:00", "08:00", "09:00",
                      "10:00", "11:00"],
            "days": list(range(7)), "anchor": 0,
            "last_run": 0, "runs": 0}
        clean = app._sanitize_me(me)["eval_schedule"]
        # Sorted, deduped, invalid dropped, capped at 6.
        self.assertEqual(clean["times"],
                         ["06:00", "07:00", "08:00", "09:00",
                          "10:00", "11:00"])
        self.assertEqual(clean["at"], "06:00")
        # All-invalid list: no slots, never due, never spends.
        me2 = multi_me()
        me2["eval_schedule"]["times"] = ["nope", 42]
        clean2 = app._sanitize_me(me2)["eval_schedule"]
        self.assertEqual(clean2["times"], [])
        dec = app.frontier_eval_schedule_decision(
            me2, now=THU_NOON)
        self.assertFalse(dec["run"])
        self.assertEqual(dec["next_due"], 0)
        # Non-list times falls back to the legacy single slot.
        me3 = multi_me()
        me3["eval_schedule"]["times"] = "19:00"
        clean3 = app._sanitize_me(me3)["eval_schedule"]
        self.assertEqual(clean3["times"], ["07:00"])

    def test_configure_validation_and_backcompat(self):
        me = multi_me()
        before = list(me["eval_schedule"]["times"])
        for bad in ([], ["7am"], ["07:00", "25:00"],
                    ["0%d:00" % i for i in range(7)], "07:00"):
            with self.assertRaises(ValueError):
                app.frontier_eval_schedule_configure(
                    me, mode="wallclock", times=bad,
                    now=THU_NOON)
            self.assertEqual(me["eval_schedule"]["times"], before)
        # Unsorted/duplicated input normalises.
        app.frontier_eval_schedule_configure(
            me, mode="wallclock",
            times=["19:00", "07:00", "19:00"], now=THU_0600)
        self.assertEqual(me["eval_schedule"]["times"],
                         ["07:00", "19:00"])
        # Legacy at= still works and means one slot.
        app.frontier_eval_schedule_configure(
            me, mode="wallclock", at="08:30", now=THU_0600)
        self.assertEqual(me["eval_schedule"]["times"], ["08:30"])
        self.assertEqual(me["eval_schedule"]["at"], "08:30")
        sched = app.frontier_eval_schedule(me, now=THU_0600)
        self.assertEqual(sched["describe"], "daily at 08:30")

    def test_chat_doors_multiple_slots(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        reply, tool = app.delegate_chat(
            me, "schedule evals daily at 7am and 7pm",
            "schedule evals daily at 7am and 7pm")
        self.assertEqual(tool, "frontier.eval")
        sched = app.frontier_eval_schedule(me)
        self.assertEqual(sched["mode"], "wallclock")
        self.assertEqual(sched["times"], ["07:00", "19:00"])
        self.assertIn("daily at 07:00 and 19:00", reply)
        reply, _ = app.delegate_chat(
            me, "schedule evals weekdays at 07:00, 12:30 and 19:00",
            "schedule evals weekdays at 07:00, 12:30 and 19:00")
        sched = app.frontier_eval_schedule(me)
        self.assertEqual(sched["days"], [0, 1, 2, 3, 4])
        self.assertEqual(sched["times"],
                         ["07:00", "12:30", "19:00"])
        self.assertIn("weekdays at 07:00, 12:30 and 19:00", reply)
        # Invalid time in the list: refused, config unchanged.
        reply, _ = app.delegate_chat(
            me, "schedule evals daily at 07:00 and 25:00",
            "schedule evals daily at 07:00 and 25:00")
        self.assertIn("Nothing changed", reply)
        sched = app.frontier_eval_schedule(me)
        self.assertEqual(sched["times"],
                         ["07:00", "12:30", "19:00"])
        # Interval command still switches mode back.
        reply, _ = app.delegate_chat(
            me, "schedule evals every 6 hours",
            "schedule evals every 6 hours")
        sched = app.frontier_eval_schedule(me)
        self.assertEqual(sched["mode"], "interval")
        self.assertEqual(sched["interval_hours"], 6)

    def test_background_tick_multi_slot_preserves_times(self):
        me = multi_me(times=("12:00", "19:00"))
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
        self.assertEqual(sched["times"], ["12:00", "19:00"])
        self.assertEqual(sched["next_due_wall"],
                         "2026-01-01 19:00")

    def test_health_status_brief_surface(self):
        health = app.eval_suite_status()
        self.assertEqual(health["version"],
                         "eval-suite-multislot-v1")
        self.assertTrue(health["wallclock_runner"])
        self.assertTrue(health["multi_slot_runner"])
        self.assertFalse(health["live"])
        me = multi_me()
        st = app.frontier_eval_status(me)
        self.assertEqual(st["suite_replay"]["version"],
                         "eval-suite-multislot-v1")
        sched = st["suite_replay"]["schedule"]
        self.assertEqual(sched["times"], ["07:00", "19:00"])
        self.assertFalse(st["live"])
        brief = app.frontier_brief(me, now=THU_0600)
        self.assertEqual(brief["eval_schedule"]["describe"],
                         "daily at 07:00 and 19:00")
        self.assertIn("eval_schedule", app._IMPORT_NEVER)
        self.assertIn("eval_schedule", app._EXPORT_DROP)

if __name__ == "__main__":
    unittest.main()
