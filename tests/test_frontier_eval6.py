"""frontier-eval6: fold replay into the suite verdict, opt-in.

Replay was on-demand only: the suite could pass while the current
brain regressed on a pinned prompt, and a replay failure never
became a suite regression. Folding is explicit (model cost), a
replay pass never launders a recorded fail, insufficient never
passes, and a plain suite run preserves replay regressions."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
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

class FrontierEval6(unittest.TestCase):
    def test_default_suite_does_not_replay_or_spend(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        calls = []
        try:
            app.register_eval_replay_runner(
                lambda p, c: calls.append(p) or ("bay 9", "t"))
            suite = app.frontier_eval_suite(me)
        finally:
            app.register_eval_replay_runner(app._eval5_model_runner)
        self.assertEqual(calls, [])
        self.assertFalse(suite["replay"]["folded"])
        self.assertIsNone(suite["replay"]["verdict"])
        self.assertNotIn("replay-evals",
                         [c["id"] for c in suite["cases"]])
        self.assertNotIn("eval_replay", me)

    def test_folded_replay_fail_fails_suite_and_regresses(self):
        me = me_with()  # recorded reply passes
        out = app.frontier_eval_pin(me, PROMPT, ASSERTS,
                                    replayable=True)
        suite = app.frontier_eval_run(
            me, replay=True,
            runner=lambda p, c: {"reply": "Sealed in bay 9.",
                                 "tool": "t", "route": "local",
                                 "provider": "local", "model": "",
                                 "attempts": 0})
        self.assertEqual(suite["verdict"], "fail")
        self.assertTrue(suite["replay"]["folded"])
        self.assertEqual(suite["replay"]["verdict"], "fail")
        ids = [c["id"] for c in suite["cases"]]
        self.assertIn("replay-evals", ids)
        self.assertIn("replay-" + out["id"], ids)
        reg_ids = [r["id"] for r in me["eval_regressions"]]
        self.assertIn("replay-evals", reg_ids)
        self.assertIn("replay-" + out["id"], reg_ids)
        self.assertTrue(me["eval_last"]["replay_folded"])
        self.assertEqual(me["eval_last"]["replay_verdict"], "fail")
        self.assertNotIn("quokka", str(suite))
        self.assertNotIn("bay 9", str(suite["replay"]))

    def test_replay_pass_never_launders_recorded_fail(self):
        me = me_with("Sealed in bay 9.")
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        suite = app.frontier_eval_run(
            me, replay=True, runner=lambda p, c: ("bay 4", "t"))
        self.assertEqual(suite["replay"]["verdict"], "pass")
        self.assertEqual(suite["pinned"]["verdict"], "fail")
        self.assertEqual(suite["verdict"], "fail")
        reg_ids = [r["id"] for r in me["eval_regressions"]]
        self.assertNotIn("replay-evals", reg_ids)
        self.assertTrue(any(i.startswith("pin-") for i in reg_ids))

    def test_folded_insufficient_never_passes(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS)  # hash-only
        suite = app.frontier_eval_suite(
            me, replay=True, runner=lambda p, c: ("bay 4", "t"))
        self.assertEqual(suite["replay"]["verdict"], "insufficient")
        self.assertEqual(suite["verdict"], "insufficient")
        agg = [c for c in suite["cases"]
               if c["id"] == "replay-evals"][0]
        self.assertEqual(agg["verdict"], "insufficient")
        self.assertIn("replay:prompt_not_stored", agg["failures"])
        # explicit fold with no pins is insufficient, not a pass
        empty = me_with()
        suite = app.frontier_eval_suite(empty, replay=True)
        self.assertEqual(suite["verdict"], "insufficient")
        agg = [c for c in suite["cases"]
               if c["id"] == "replay-evals"][0]
        self.assertIn("replay:no_pins", agg["failures"])

    def test_plain_run_preserves_replay_regression(self):
        me = me_with()
        out = app.frontier_eval_pin(me, PROMPT, ASSERTS,
                                    replayable=True)
        app.frontier_eval_run(me, replay=True,
                              runner=lambda p, c: ("bay 9", "t"))
        plain = app.frontier_eval_run(me)  # recorded still passes
        reg_ids = [r["id"] for r in me["eval_regressions"]]
        self.assertIn("replay-" + out["id"], reg_ids)
        self.assertFalse(me["eval_last"]["replay_folded"])
        st = app.frontier_eval_status(me)
        self.assertTrue(st["inconsistent"])
        self.assertGreaterEqual(
            st["suite_replay"]["preserved_regressions"], 1)
        # only a folded replay pass clears it
        app.frontier_eval_run(me, replay=True,
                              runner=lambda p, c: ("bay 4", "t"))
        reg_ids = [r["id"] for r in me["eval_regressions"]]
        self.assertNotIn("replay-" + out["id"], reg_ids)
        self.assertNotIn("replay-evals", reg_ids)

    def test_model_cost_only_on_opt_in(self):
        me = me_with()
        me["facts"] = ["quokka parcel is in bay 4"]
        app.frontier_eval_pin(me, "explain where the quokka parcel is",
                              ASSERTS, replayable=True)
        calls = []
        mock, groq = app.MOCK, app.groq_chat
        env = os.environ.get("GEMINI_API_KEY")
        try:
            app.MOCK = False
            os.environ["GEMINI_API_KEY"] = "test-only-not-a-real-key"
            def fake(me_copy, msg, max_tokens=800, isolated=False,
                     deadline=None):
                calls.append(msg)
                app.record_brain_receipt(
                    me_copy, "groq", "openai/gpt-oss-120b",
                    attempts=[], ok=True)
                return "The parcel is sealed in bay 4."
            app.groq_chat = fake
            app.frontier_eval_suite(me)
            self.assertEqual(calls, [])
            suite = app.frontier_eval_suite(me, replay=True)
            self.assertEqual(len(calls), 1)
            self.assertEqual(suite["replay"]["model_replayed"], 1)
            self.assertEqual(suite["replay"]["verdict"], "pass")
        finally:
            app.MOCK, app.groq_chat = mock, groq
            if env is None:
                os.environ.pop("GEMINI_API_KEY", None)
            else:
                os.environ["GEMINI_API_KEY"] = env

    def test_chat_door_and_plain_note(self):
        me = {"identity": {}, "identity_meta": {},
              "identity_since": {}, "fact_history": [], "facts": [],
              "tasks": [], "reminders": [],
              "settings": {"authority": "recommend"},
              "chats": [{"id": "chat-A", "messages": [
                  {"you": "hello", "devon": "Hello there.",
                   "tool": "greet"}]}],
              "chat": [{"you": "hello", "devon": "Hello there."}],
              "delegate_ledger": [], "artifacts": []}
        app.frontier_eval_pin(me, "hello",
                              [{"op": "min_words", "value": 1}],
                              replayable=True)
        reply, tool = app.delegate_chat(me, "run evals", "run evals")
        self.assertEqual(tool, "frontier.eval")
        self.assertIn("Replay not folded", reply)
        self.assertIn("run evals with replay", reply)
        reply, tool = app.delegate_chat(
            me, "run evals with replay", "run evals with replay")
        self.assertEqual(tool, "frontier.eval")
        self.assertIn("Replay folded", reply)
        self.assertIn("not live", reply)
        self.assertTrue(me["eval_last"]["replay_folded"])

    def test_forged_state_and_eval_door_guard(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        me["eval_replay"] = {"verdict": "pass", "pins": 1,
                             "passing": 1}
        me["eval_last"] = {"verdict": "pass", "counts": {},
                           "replay_folded": "yes",
                           "replay_verdict": "live"}
        suite = app.frontier_eval_suite(me)  # cached pass not trusted
        self.assertFalse(suite["replay"]["folded"])
        clean = app._sanitize_me(dict(me))
        self.assertIs(clean["eval_last"]["replay_folded"], False)
        self.assertIsNone(clean["eval_last"]["replay_verdict"])
        st = app.frontier_eval_status(me)
        self.assertEqual(st["suite_replay"]["version"],
                         "eval-suite-multislot-v1")
        self.assertFalse(st["suite_replay"]["folded"])
        self.assertFalse(st["live"])
        # a pin on the eval door itself never recurses
        me2 = me_with()
        app.frontier_eval_pin(me2, "run evals with replay",
                              [{"op": "contains", "value": "pass"}],
                              replayable=True)
        suite = app.frontier_eval_suite(
            me2, replay=True,
            runner=lambda p, c: self.fail("door replayed"))
        self.assertEqual(suite["replay"]["verdict"], "insufficient")
        agg = [c for c in suite["cases"]
               if c["id"] == "replay-evals"][0]
        self.assertIn("replay:eval_door_not_replayed",
                      agg["failures"])
        self.assertEqual(app.eval_suite_status()["version"],
                         "eval-suite-multislot-v1")
        self.assertFalse(app.eval_suite_status()["live"])

    def test_flaky_trials_fold_as_fail(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        seq = iter([("bay 4", "t"), ("bay 9", "t")])
        suite = app.frontier_eval_suite(
            me, replay=True, runner=lambda p, c: next(seq), trials=2)
        self.assertEqual(suite["replay"]["verdict"], "fail")
        self.assertEqual(suite["verdict"], "fail")
        agg = [c for c in suite["cases"]
               if c["id"] == "replay-evals"][0]
        self.assertIn("replay:flaky", agg["failures"])

if __name__ == "__main__":
    unittest.main()
