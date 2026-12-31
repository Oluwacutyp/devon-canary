"""frontier-eval5: model-chain replay runner wiring.

Open-ended pinned prompts replay through the real brain chain
(BYOK -> Groq ladder -> Gemini env via groq_chat) on the isolated
copy; local doors still win first; unavailable/exhausted chain is
insufficient, never fake pass/fail; provider/model surface, text
never leaks. Chain is faked at the groq_chat seam in tests."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

def me_with():
    return {"identity": {}, "identity_meta": {}, "identity_since": {},
            "fact_history": [], "facts": ["quokka parcel is in bay 4"],
            "tasks": [], "reminders": [],
            "settings": {"authority": "recommend"},
            "chats": [{"id": "chat-A", "messages": [
                {"you": "where is the quokka parcel?",
                 "devon": "Sealed in bay 9, marker ZQX-991.",
                 "tool": "quokka.answer"}]}],
            "chat": [{"you": "where is the quokka parcel?",
                      "devon": "Sealed in bay 9, marker ZQX-991."}],
            "delegate_ledger": [], "artifacts": []}

PROMPT = "explain where the quokka parcel is"
ASSERTS = [{"op": "contains", "value": "bay 4"},
           {"op": "not_contains", "value": "bay 9"}]

class FrontierEval5(unittest.TestCase):
    def setUp(self):
        self._mock = app.MOCK
        self._groq = app.groq_chat
        self._gw = app.brain_gateway
        self._env = os.environ.get("GEMINI_API_KEY")
        self.calls = []
    def tearDown(self):
        app.MOCK = self._mock
        app.groq_chat = self._groq
        app.brain_gateway = self._gw
        if self._env is None:
            os.environ.pop("GEMINI_API_KEY", None)
        else:
            os.environ["GEMINI_API_KEY"] = self._env
        os.environ.pop("DEVON_EVAL_REPLAY_MODEL_BUDGET", None)
    def fake_chain(self, reply="The parcel is sealed in bay 4."):
        app.MOCK = False
        os.environ["GEMINI_API_KEY"] = "test-only-not-a-real-key"
        def fake(me_copy, msg, max_tokens=800, isolated=False,
                 deadline=None):
            self.calls.append({"msg": msg,
                               "chat": list(me_copy.get("chat") or []),
                               "facts": list(me_copy.get("facts") or []),
                               "deadline": deadline})
            app.record_brain_receipt(
                me_copy, "groq", "openai/gpt-oss-120b",
                attempts=["qwen (429 TPM)"], ok=True)
            return reply
        app.groq_chat = fake
    def test_open_ended_replays_via_model_chain(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        self.fake_chain()
        rep = app.frontier_eval_replay(me)
        self.assertEqual(rep["verdict"], "pass")
        self.assertEqual(rep["model_replayed"], 1)
        self.assertEqual(rep["local_replayed"], 0)
        case = rep["cases"][0]
        self.assertEqual(case["route"], "model")
        self.assertEqual(case["provider"], "groq")
        self.assertEqual(case["model"], "openai/gpt-oss-120b")
        self.assertEqual(case["attempts"], 1)
        # fresh turn: prior chat cleared on copy, facts kept,
        # original history untouched, recorded fail not laundered
        self.assertEqual(self.calls[0]["chat"], [])
        self.assertTrue(self.calls[0]["facts"])
        self.assertEqual(len(me["chat"]), 1)
        self.assertEqual(app.frontier_eval_pinned(me)["verdict"],
                         "insufficient")
        for blob in (str(rep), str(me["eval_replay"])):
            self.assertNotIn("quokka", blob)
            self.assertNotIn("bay 4", blob)
        self.assertEqual(me["eval_replay"]["model_replayed"], 1)
        clean = app._sanitize_me(dict(me))
        self.assertEqual(clean["eval_replay"]["model_replayed"], 1)
    def test_local_door_wins_before_model(self):
        me = me_with()
        app.frontier_eval_pin(me, "hello",
                              [{"op": "min_words", "value": 1}],
                              replayable=True)
        self.fake_chain()
        rep = app.frontier_eval_replay(me)
        self.assertEqual(rep["verdict"], "pass")
        self.assertEqual(rep["local_replayed"], 1)
        self.assertEqual(self.calls, [])
    def test_unavailable_and_exhausted_insufficient(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        app.MOCK = False
        os.environ.pop("GEMINI_API_KEY", None)
        os.environ.pop("GOOGLE_API_KEY", None)
        app.brain_gateway = lambda: None
        rep = app.frontier_eval_replay(me)
        self.assertEqual(rep["verdict"], "insufficient")
        self.assertEqual(rep["cases"][0]["failures"],
                         ["replay:model_chain_unavailable"])
        self.fake_chain()
        def exhausted(me_copy, msg, **kw):
            raise RuntimeError("brain ladder exhausted (BYOK, then "
                               "Groq models, then Gemini): x")
        app.groq_chat = exhausted
        rep = app.frontier_eval_replay(me)
        self.assertEqual(rep["verdict"], "insufficient")
        self.assertEqual(rep["cases"][0]["failures"],
                         ["replay:model_chain_exhausted"])
    def test_mock_keeps_no_local_route(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        app.MOCK = True
        rep = app.frontier_eval_replay(me)
        self.assertEqual(rep["cases"][0]["failures"],
                         ["replay:no_local_route"])
    def test_budget_cap_and_secret_not_sent(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        app.frontier_eval_pin(me, "describe the quokka depot",
                              ASSERTS, replayable=True)
        self.fake_chain()
        os.environ["DEVON_EVAL_REPLAY_MODEL_BUDGET"] = "1"
        rep = app.frontier_eval_replay(me)
        self.assertEqual(len(self.calls), 1)
        reasons = [c["failures"] for c in rep["cases"]]
        self.assertIn(["replay:model_budget_exhausted"], reasons)
        # secret-shaped prompt never reaches the chain
        out = app._eval5_model_runner(
            "my api key is sk-" + "a" * 40, me_with())
        self.assertEqual(out["insufficient"],
                         "secret_prompt_not_sent")
        self.assertEqual(len(self.calls), 1)
    def test_status_chain_and_chat_reply(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        self.fake_chain()
        st = app.frontier_eval_status(me)
        self.assertTrue(st["replay_chain"]["available"])
        self.assertIn("gemini-env", st["replay_chain"]["providers"])
        self.assertFalse(st["live"])
        self.assertNotIn("test-only", str(st))
        reply, tool = app.delegate_chat(me, "replay pinned evals",
                                        "replay pinned evals")
        self.assertEqual(tool, "frontier.eval")
        self.assertIn("1 via model chain", reply)
        self.assertNotIn("quokka", reply)
        self.assertNotIn("bay 4", reply)
    def test_wrong_model_reply_fails_named(self):
        me = me_with()
        app.frontier_eval_pin(me, PROMPT, ASSERTS, replayable=True)
        self.fake_chain(reply="Sealed in bay 9.")
        rep = app.frontier_eval_replay(me)
        self.assertEqual(rep["verdict"], "fail")
        self.assertEqual(rep["model_replayed"], 1)
        self.assertTrue(rep["cases"][0]["failures"])
        self.assertNotIn("bay 9", str(rep))

if __name__ == "__main__":
    unittest.main()
