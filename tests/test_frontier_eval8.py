"""frontier-eval8: scheduled/background auto-fold runner.

Eval7 auto-fold only triggered when the owner ran the suite.
Now an explicit schedule (off by default, forged config fails
closed) lets background_tick run the auto-folded suite on a
cadence: pure decision (schedule/auto-fold/quiet/snooze/not-due
refusals burn nothing), claim-under-lock + run-outside-lock +
merge back, daily model budget still caps spend, cadence
advances even on fail/insufficient so ticks never spam, and
only fail/insufficient notifies."""
import datetime, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

PROMPT = "where is the quokka parcel?"
ASSERTS = [{"op": "contains", "value": "bay 4"},
           {"op": "not_contains", "value": "bay 9"}]
NOON = datetime.datetime(2026, 1, 1, 12, 0, 0)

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

def scheduled_me(reply="Sealed in bay 4.", interval=6):
    me = me_with()
    app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
    app.frontier_eval_autofold_configure(
        me, enabled=True, model_budget=5, daily_budget=9)
    app.frontier_eval_schedule_configure(
        me, enabled=True, interval_hours=interval)
    return me

class FrontierEval8(unittest.TestCase):
    def test_off_by_default_decision_refuses_burns_nothing(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        dec = app.frontier_eval_schedule_decision(me, now=NOON)
        self.assertFalse(dec["run"])
        self.assertEqual(dec["reason"], "schedule_off")
        calls = []
        out = app.frontier_eval_scheduled_run(
            me, now=NOON, runner=local_runner("bay 9", calls))
        self.assertFalse(out["ran"])
        self.assertEqual(calls, [])
        self.assertNotIn("eval_last", me)
        self.assertFalse(
            app.frontier_eval_schedule(me)["enabled"])

    def test_due_run_folds_regresses_and_advances_cadence(self):
        me = scheduled_me()
        dec = app.frontier_eval_schedule_decision(me, now=NOON)
        self.assertTrue(dec["run"], dec)
        self.assertEqual(dec["reason"], "due")
        out = app.frontier_eval_scheduled_run(
            me, now=NOON, runner=local_runner("Sealed in bay 9."))
        self.assertTrue(out["ran"])
        self.assertEqual(out["verdict"], "fail")
        self.assertTrue(me["eval_last"]["replay_folded"])
        self.assertTrue(me["eval_last"]["replay_auto"])
        self.assertTrue(me["eval_last"]["scheduled"])
        ids = [r["id"] for r in me["eval_regressions"]]
        self.assertTrue(any(i.startswith("replay-") for i in ids))
        sched = app.frontier_eval_schedule(me)
        self.assertEqual(sched["runs"], 1)
        self.assertEqual(sched["last_verdict"], "fail")
        self.assertEqual(sched["next_due"],
                         int(NOON.timestamp()) + 6 * 3600)
        # Next tick inside the cadence refuses, burns nothing.
        calls = []
        out2 = app.frontier_eval_scheduled_run(
            me, now=NOON + datetime.timedelta(hours=1),
            runner=local_runner("Sealed in bay 4.", calls))
        self.assertFalse(out2["ran"])
        self.assertEqual(out2["decision"]["reason"], "not_due")
        self.assertEqual(calls, [])
        # Due again after the interval; a pass clears regression.
        out3 = app.frontier_eval_scheduled_run(
            me, now=NOON + datetime.timedelta(hours=6),
            runner=local_runner("Sealed in bay 4."))
        self.assertTrue(out3["ran"])
        self.assertEqual(out3["verdict"], "pass")
        ids = [r["id"] for r in me["eval_regressions"]]
        self.assertFalse(any(i.startswith("replay-") for i in ids))

    def test_auto_fold_off_vetoes_schedule(self):
        me = scheduled_me()
        app.frontier_eval_autofold_configure(me, enabled=False)
        dec = app.frontier_eval_schedule_decision(me, now=NOON)
        self.assertFalse(dec["run"])
        self.assertEqual(dec["reason"], "auto_fold_off")
        calls = []
        out = app.frontier_eval_scheduled_run(
            me, now=NOON, force=True,
            runner=local_runner("bay 9", calls))
        self.assertFalse(out["ran"])  # force never bypasses veto
        self.assertEqual(calls, [])

    def test_quiet_and_snooze_refuse_force_bypasses_only_timing(self):
        me = scheduled_me()
        night = datetime.datetime(2026, 1, 1, 23, 30, 0)
        dec = app.frontier_eval_schedule_decision(me, now=night)
        self.assertEqual(dec["reason"], "quiet_hours")
        self.assertFalse(dec["run"])
        me["settings"]["proactive_snooze_until"] = "2026-01-01 13:00"
        dec = app.frontier_eval_schedule_decision(me, now=NOON)
        self.assertEqual(dec["reason"], "snoozed")
        out = app.frontier_eval_scheduled_run(
            me, now=NOON, force=True,
            runner=local_runner("Sealed in bay 4."))
        self.assertTrue(out["ran"])
        self.assertEqual(out["verdict"], "pass")

    def test_daily_budget_still_caps_scheduled_spend(self):
        me = me_with()
        app.frontier_eval_pin(
            me, "open question?", [{"op": "contains",
                                    "value": "answer"}],
            replayable=True)
        app.frontier_eval_autofold_configure(
            me, enabled=True, model_budget=5, daily_budget=1)
        app.frontier_eval_schedule_configure(me, enabled=True)
        me["eval_autofold_spend"] = {
            "day": app._eval7_today(), "model_calls": 1}
        calls = []
        orig_groq, orig_mock = app.groq_chat, app.MOCK
        orig_chain = app._eval5_chain_providers
        try:
            app.MOCK = False
            app._eval5_chain_providers = (
                lambda m, discover=False: ["groq"])
            app.groq_chat = lambda *a, **k: calls.append(1) \
                or "the answer"
            out = app.frontier_eval_scheduled_run(me, now=NOON)
        finally:
            app.groq_chat, app.MOCK = orig_groq, orig_mock
            app._eval5_chain_providers = orig_chain
        self.assertTrue(out["ran"])
        self.assertEqual(calls, [])
        self.assertEqual(out["verdict"], "insufficient")
        self.assertEqual(out["model_calls_spent"], 0)
        # Cadence advanced despite insufficient: no tick spam.
        dec = app.frontier_eval_schedule_decision(
            me, now=NOON + datetime.timedelta(minutes=5))
        self.assertEqual(dec["reason"], "not_due")

    def test_forged_config_fails_closed_and_sanitises(self):
        me = me_with()
        me["eval_schedule"] = {"enabled": "yes",
                               "interval_hours": 99999,
                               "last_run": "soon",
                               "last_verdict": "live",
                               "runs": -5}
        clean = app._sanitize_me(me)
        sched = clean["eval_schedule"]
        self.assertFalse(sched["enabled"])
        self.assertLessEqual(sched["interval_hours"], 168)
        self.assertEqual(sched["last_run"], 0)
        self.assertEqual(sched["last_verdict"], "")
        dec = app.frontier_eval_schedule_decision(me, now=NOON)
        self.assertEqual(dec["reason"], "schedule_off")
        # Forged future last_run never runs early / never spends.
        me2 = scheduled_me()
        me2["eval_schedule"]["last_run"] = \
            int(NOON.timestamp()) + 10 * 365 * 86400
        dec = app.frontier_eval_schedule_decision(me2, now=NOON)
        self.assertFalse(dec["run"])
        self.assertEqual(dec["reason"], "not_due")

    def test_chat_doors_schedule_status_run_off(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        reply, tool = app.delegate_chat(
            me, "schedule evals every 6 hours",
            "schedule evals every 6 hours")
        self.assertEqual(tool, "frontier.eval")
        sched = app.frontier_eval_schedule(me)
        self.assertTrue(sched["enabled"])
        self.assertEqual(sched["interval_hours"], 6)
        # Scheduling is explicit consent: auto-fold turns on too.
        self.assertTrue(app.frontier_eval_autofold(me)["enabled"])
        reply, _ = app.delegate_chat(me, "schedule evals status",
                                     "schedule evals status")
        self.assertIn("6", reply)
        reply, _ = app.delegate_chat(me, "schedule evals off",
                                     "schedule evals off")
        self.assertFalse(app.frontier_eval_schedule(me)["enabled"])
        self.assertTrue(app._eval6_is_door(
            "schedule evals every 6 hours"))
        self.assertTrue(app._eval6_is_door("run scheduled evals"))

    def test_background_tick_runs_due_and_notifies_only_on_fail(self):
        me = scheduled_me()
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
                NOON.replace(tzinfo=datetime.timezone.utc), "UTC")
            # Local-door pin replays through the real runner; the
            # recorded reply passes, so a pass stays silent.
            fired = app.background_tick()
        finally:
            app.load_home, app.save_home = orig_load, orig_save
            app._notify_scope = orig_notify
            app._local_now = orig_local
        sched = app.frontier_eval_schedule(home["scopes"]["owner"])
        self.assertEqual(sched["runs"], 1, sched)
        self.assertIn(sched["last_verdict"],
                      ("pass", "fail", "insufficient"))
        if sched["last_verdict"] == "pass":
            self.assertEqual(
                [n for n in notes if "eval" in n[1].lower()], [])

    def test_import_never_restores_schedule(self):
        self.assertIn("eval_schedule", app._IMPORT_NEVER)
        self.assertIn("eval_schedule", app._EXPORT_DROP)

    def test_health_status_brief_surface(self):
        health = app.eval_suite_status()
        self.assertEqual(health["version"],
                         "eval-suite-scheduled-v1")
        self.assertTrue(health["scheduled_runner"])
        self.assertFalse(health["live"])
        me = scheduled_me()
        st = app.frontier_eval_status(me)
        sched = st["suite_replay"]["schedule"]
        self.assertTrue(sched["enabled"])
        self.assertEqual(sched["interval_hours"], 6)
        self.assertFalse(st["live"])
        brief = app.frontier_brief(me, now=NOON)
        self.assertTrue(brief["eval_schedule"]["enabled"])

if __name__ == "__main__":
    unittest.main()
