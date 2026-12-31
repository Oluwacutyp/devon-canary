"""frontier-eval4: pinned prompt replay against current brain.

Eval3 pins grade recorded replies only, so a fixed brain still
shows failing until a correct reply is recorded. Replay re-asks
now on an isolated copy, grades fresh replies, never touches
history/regressions, never leaks prompt/reply/expected text."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

def me_with(turns):
    return {"identity": {}, "identity_meta": {}, "identity_since": {},
            "fact_history": [], "facts": [], "tasks": [],
            "reminders": [], "settings": {"authority": "recommend"},
            "chats": [{"id": "chat-A", "messages": list(turns)}],
            "chat": list(turns), "delegate_ledger": [], "artifacts": []}

WRONG = [{"you": "where is the quokka parcel?",
          "devon": "Sealed in bay 9, marker ZQX-991.",
          "tool": "quokka.answer"}]
PROMPT = "where is the quokka parcel?"
ASSERTS = [{"op": "contains", "value": "bay 4"},
           {"op": "not_contains", "value": "bay 9"}]

class FrontierEval4(unittest.TestCase):
    def test_replay_pass_does_not_launder_recorded(self):
        me = me_with(WRONG)
        app.frontier_eval_pin(me, PROMPT, ASSERTS)
        self.assertEqual(app.frontier_eval_pinned(me)["verdict"], "fail")
        rep = app.frontier_eval_replay(
            me, prompts=[PROMPT],
            runner=lambda p, c: ("Sealed in Bay-4 now.", "quokka.answer"))
        self.assertEqual(rep["verdict"], "pass")
        self.assertEqual(rep["passing"], 1)
        # history still wrong: recorded verdict unchanged
        self.assertEqual(app.frontier_eval_pinned(me)["verdict"], "fail")
        self.assertEqual(len(me["chats"][0]["messages"]), 1)
        for blob in (str(rep), str(me["eval_replay"])):
            self.assertNotIn("quokka", blob)
            self.assertNotIn("bay 4", blob)
            self.assertNotIn("Bay-4", blob)
    def test_no_stored_prompt_insufficient_then_replayable(self):
        me = me_with(WRONG)
        app.frontier_eval_pin(me, PROMPT, ASSERTS)
        self.assertNotIn("quokka", str(me["eval_pins"]))
        rep = app.frontier_eval_replay(
            me, runner=lambda p, c: ("bay 4", "t"))
        self.assertEqual(rep["verdict"], "insufficient")
        self.assertEqual(rep["cases"][0]["failures"],
                         ["replay:prompt_not_stored"])
        out = app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        self.assertTrue(out["replayable"])
        rep = app.frontier_eval_replay(
            me, runner=lambda p, c: ("bay 4", "t"))
        self.assertEqual(rep["verdict"], "pass")
        # re-pin without opt-in drops stored prompt again
        app.frontier_eval_pin(me, PROMPT, ASSERTS)
        self.assertNotIn("quokka", str(me["eval_pins"]))
    def test_isolated_copy_mutations_discarded(self):
        me = me_with(WRONG)
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        def evil(p, c):
            c["tasks"].append({"text": "injected"})
            c["chats"][0]["messages"].append(
                {"you": PROMPT, "devon": "bay 4", "tool": "t"})
            return "bay 4", "t"
        rep = app.frontier_eval_replay(me, runner=evil)
        self.assertEqual(rep["verdict"], "pass")
        self.assertEqual(me["tasks"], [])
        self.assertEqual(len(me["chats"][0]["messages"]), 1)
        self.assertEqual(app.frontier_eval_pinned(me)["verdict"], "fail")
    def test_flaky_trials_and_runner_failures_named(self):
        me = me_with(WRONG)
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        seq = iter([("bay 4", "t"), ("bay 9", "t"), ("bay 4", "t")])
        rep = app.frontier_eval_replay(
            me, runner=lambda p, c: next(seq), trials=3)
        self.assertEqual(rep["verdict"], "fail")
        self.assertIn("replay:flaky", rep["cases"][0]["failures"])
        def boom(p, c):
            raise RuntimeError("secret-ish detail ZQX")
        rep = app.frontier_eval_replay(me, runner=boom)
        self.assertEqual(rep["verdict"], "fail")
        self.assertNotIn("ZQX", str(rep))
        rep = app.frontier_eval_replay(me, runner=lambda p, c: None)
        self.assertEqual(rep["verdict"], "insufficient")
        rep = app.frontier_eval_replay(me, runner=lambda p, c: ("", "t"))
        self.assertEqual(rep["verdict"], "fail")
    def test_default_runner_local_door_and_no_route(self):
        me = me_with([])
        app.frontier_eval_pin(me, "pinned evals",
                              [{"op": "contains", "value": "pinned"}],
                              replayable=True)
        rep = app.frontier_eval_replay(me)
        self.assertEqual(rep["verdict"], "pass")
        me2 = me_with([])
        app.frontier_eval_pin(me2, "explain quokka thermodynamics",
                              [{"op": "contains", "value": "entropy"}],
                              replayable=True)
        rep = app.frontier_eval_replay(me2)
        self.assertEqual(rep["verdict"], "insufficient")
        self.assertEqual(rep["cases"][0]["failures"],
                         ["replay:no_local_route"])
    def test_chat_doors(self):
        me = me_with(WRONG)
        out = app.delegate_chat(
            me, "pin eval replayable: " + PROMPT + " => contains: bay 4",
            "pin eval replayable: " + PROMPT + " => contains: bay 4")
        self.assertIn("replayable", out[0])
        out = app.delegate_chat(me, "replay pinned evals",
                                "replay pinned evals")
        self.assertIn("Replayed pinned evals", out[0])
        self.assertIn("not live", out[0])
        me2 = me_with(WRONG)
        app.frontier_eval_pin(me2, PROMPT, ASSERTS)
        out = app.delegate_chat(me2, "replay pinned eval: " + PROMPT,
                                "replay pinned eval: " + PROMPT)
        self.assertIn("Replayed pinned evals", out[0])
        self.assertNotIn("quokka", out[0])
    def test_forged_prompt_and_summary_sanitised(self):
        me = me_with(WRONG)
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        me["eval_pins"][0]["prompt"] = "a different prompt entirely"
        pins, _ = app._eval3_clean_pins(me)
        self.assertNotIn("prompt", list(pins.values())[0])
        me["eval_replay"] = {"verdict": "pass", "pins": "x",
                             "passing": 999999999}
        clean = app._sanitize_me(me)
        self.assertEqual(clean["eval_replay"]["pins"], 0)
        self.assertLessEqual(clean["eval_replay"]["passing"], 100000)
        self.assertIn("eval_replay", app._blank())
        st = app.frontier_eval_status(me)
        self.assertIn("replay", st)
        self.assertFalse(st["live"])
    def test_registered_runner_code_only(self):
        me = me_with(WRONG)
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        try:
            app.register_eval_replay_runner(
                lambda p, c: ("bay 4", "t"))
            self.assertEqual(app.frontier_eval_replay(me)["verdict"],
                             "pass")
        finally:
            app.register_eval_replay_runner(None)
        self.assertEqual(app.frontier_eval_replay(me)["verdict"],
                         "insufficient")

if __name__ == "__main__":
    unittest.main()
