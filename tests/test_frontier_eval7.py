"""frontier-eval7: owner-configured auto-fold with model budget.

Eval6 fold was opt-in per run; owners who want every suite run to
re-grade the current brain had to remember the door, with no
per-run/daily spend cap of their own. Now auto-fold is explicit
owner config (off by default, forged config fails closed), a
plain suite run folds only when enabled, explicit without-replay
always wins, and model spend is capped per run and per day with
the spend ledger sanitised and never imported."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

PROMPT = "where is the quokka parcel?"
ASSERTS = [{"op": "contains", "value": "bay 4"},
           {"op": "not_contains", "value": "bay 9"}]

def me_with(reply="Sealed in bay 4."):
    turn = {"you": PROMPT, "devon": reply, "tool": "quokka.answer"}
    return {"identity": {}, "identity_meta": {}, "identity_since": {},
            "fact_history": [], "facts": [], "tasks": [],
            "reminders": [], "settings": {"authority": "recommend"},
            "chats": [{"id": "chat-A", "messages": [dict(turn)]}],
            "chat": [dict(turn)], "delegate_ledger": [],
            "artifacts": []}

def local_runner(reply):
    return lambda p, c: {"reply": reply, "tool": "t",
                         "route": "local", "provider": "local",
                         "model": "", "attempts": 0}

class FrontierEval7(unittest.TestCase):
    def test_off_by_default_plain_run_never_folds(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        calls = []
        suite = app.frontier_eval_suite(
            me, runner=lambda p, c: calls.append(p)
            or ("bay 9", "t"))
        self.assertEqual(calls, [])
        self.assertFalse(suite["replay"]["folded"])
        self.assertFalse(suite["replay"]["auto"]["enabled"])
        st = app.frontier_eval_status(me)
        self.assertFalse(st["suite_replay"]["auto"]["enabled"])

    def test_enabled_plain_run_auto_folds_and_regresses(self):
        me = me_with()
        out = app.frontier_eval_pin(me, PROMPT, ASSERTS,
                                    replayable=True)
        cfg = app.frontier_eval_autofold_configure(
            me, enabled=True, model_budget=5, daily_budget=9)
        self.assertTrue(cfg["enabled"])
        self.assertEqual(cfg["model_budget"], 5)
        suite = app.frontier_eval_run(
            me, runner=local_runner("Sealed in bay 9."))
        self.assertEqual(suite["verdict"], "fail")
        self.assertTrue(suite["replay"]["folded"])
        self.assertTrue(suite["replay"]["auto"]["enabled"])
        self.assertTrue(suite["eval_last"]["replay_folded"]
                        if "eval_last" in suite else
                        me["eval_last"]["replay_folded"])
        self.assertTrue(me["eval_last"]["replay_auto"])
        ids = [r["id"] for r in me["eval_regressions"]]
        self.assertIn("replay-" + out["id"], ids)

    def test_explicit_without_replay_wins_over_auto(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        app.frontier_eval_autofold_configure(me, enabled=True)
        calls = []
        suite = app.frontier_eval_run(
            me, replay=False,
            runner=lambda p, c: calls.append(p) or ("bay 9", "t"))
        self.assertEqual(calls, [])
        self.assertFalse(suite["replay"]["folded"])
        self.assertEqual(suite["replay"]["reason"],
                         "explicit_without_replay")
        reply, tool = app.delegate_chat(
            me, "run evals without replay",
            "run evals without replay")
        self.assertEqual(tool, "frontier.eval")
        self.assertIn("not folded", reply.lower())

    def test_per_run_budget_caps_model_calls(self):
        me = me_with()
        for i in range(3):
            app.frontier_eval_pin(
                me, "open question number %d?" % i,
                [{"op": "contains", "value": "answer"}],
                replayable=True)
        app.frontier_eval_autofold_configure(
            me, enabled=True, model_budget=1, daily_budget=10)
        calls = []
        orig_groq, orig_mock = app.groq_chat, app.MOCK
        orig_chain = app._eval5_chain_providers
        try:
            app.MOCK = False
            app._eval5_chain_providers = (
                lambda m, discover=False: ["groq"])
            def fake_groq(copy, prompt, max_tokens=800,
                          deadline=None):
                calls.append(prompt)
                return "the answer"
            app.groq_chat = fake_groq
            suite = app.frontier_eval_run(me)
        finally:
            app.groq_chat, app.MOCK = orig_groq, orig_mock
            app._eval5_chain_providers = orig_chain
        self.assertEqual(len(calls), 1)
        self.assertEqual(suite["replay"]["model_calls_spent"], 1)
        self.assertEqual(suite["verdict"], "insufficient")
        spend = app.frontier_eval_status(me)["suite_replay"]["auto"]
        self.assertEqual(spend["spent_today"], 1)
        self.assertEqual(spend["daily_remaining"], 9)

    def test_daily_budget_exhausted_folds_insufficient(self):
        me = me_with()
        app.frontier_eval_pin(
            me, "open question?", [{"op": "contains",
                                    "value": "answer"}],
            replayable=True)
        app.frontier_eval_autofold_configure(
            me, enabled=True, model_budget=5, daily_budget=1)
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
            suite = app.frontier_eval_run(me)
        finally:
            app.groq_chat, app.MOCK = orig_groq, orig_mock
            app._eval5_chain_providers = orig_chain
        self.assertEqual(calls, [])
        self.assertTrue(suite["replay"]["folded"])
        self.assertEqual(suite["verdict"], "insufficient")
        self.assertEqual(
            suite["replay"]["auto"]["effective_budget"], 0)

    def test_forged_config_fails_closed_and_sanitises(self):
        me = me_with()
        me["eval_autofold"] = {"enabled": "yes",
                               "model_budget": 99999,
                               "daily_budget": -3, "trials": 99}
        me["eval_autofold_spend"] = {"day": "not-a-day",
                                     "model_calls": 10 ** 9}
        clean = app._sanitize_me(me)
        self.assertFalse(clean["eval_autofold"]["enabled"])
        self.assertLessEqual(clean["eval_autofold"]["model_budget"],
                             100)
        self.assertEqual(clean["eval_autofold_spend"]["model_calls"],
                         0)
        suite = app.frontier_eval_suite(me)
        self.assertFalse(suite["replay"]["folded"])

    def test_chat_doors_configure_and_status(self):
        me = me_with()
        reply, tool = app.delegate_chat(
            me, "auto fold evals on budget 3 daily 7",
            "auto fold evals on budget 3 daily 7")
        self.assertEqual(tool, "frontier.eval")
        cfg = app.frontier_eval_autofold(me)
        self.assertTrue(cfg["enabled"])
        self.assertEqual(cfg["model_budget"], 3)
        self.assertEqual(cfg["daily_budget"], 7)
        reply, _ = app.delegate_chat(me, "auto fold evals status",
                                     "auto fold evals status")
        self.assertIn("on", reply.lower())
        self.assertIn("3", reply)
        reply, _ = app.delegate_chat(me, "auto fold evals off",
                                     "auto fold evals off")
        self.assertFalse(app.frontier_eval_autofold(me)["enabled"])
        # eval doors themselves are never replayed
        self.assertTrue(app._eval6_is_door("auto fold evals on"))

    def test_import_never_restores_config_or_spend(self):
        self.assertIn("eval_autofold", app._IMPORT_NEVER)
        self.assertIn("eval_autofold_spend", app._IMPORT_NEVER)
        self.assertIn("eval_autofold", app._EXPORT_DROP)

    def test_health_and_status_surface(self):
        health = app.eval_suite_status()
        self.assertEqual(health["version"],
                         "eval-suite-wallclock-v1")
        self.assertFalse(health["default_folded"])
        self.assertFalse(health["live"])
        me = me_with()
        app.frontier_eval_autofold_configure(me, enabled=True)
        st = app.frontier_eval_status(me)
        auto = st["suite_replay"]["auto"]
        self.assertTrue(auto["enabled"])
        self.assertIn("spent_today", auto)
        self.assertFalse(st["live"])

if __name__ == "__main__":
    unittest.main()
