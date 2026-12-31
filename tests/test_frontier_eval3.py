"""frontier-eval3: owner-pinned expected assertions.

Eval2 graded recorded replies structurally, so a fluent but
wrong answer passed. The owner must be able to pin expected
assertions keyed by prompt hash; every recorded reply to that
prompt is graded semantically, unmatched pins are insufficient
never pass, and expected/reply text never leaks into verdicts.
Unseen domain values throughout."""
import copy, os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime(2026, 12, 31, 9, 0)

def turn(you, devon, tool="quokka.answer", **kw):
    t = {"t": "2026-12-31 09:00", "ts": 1, "you": you,
         "devon": devon, "tool": tool}
    t.update(kw)
    return t

def me_with(turns):
    return {"identity": {}, "identity_meta": {}, "identity_since": {},
            "fact_history": [], "facts": [], "tasks": [],
            "reminders": [], "settings": {"authority": "recommend"},
            "chats": [{"id": "chat-A", "messages": list(turns)}],
            "chat": list(turns),
            "delegate_ledger": [], "artifacts": []}

WRONG = [turn("where is the quokka parcel?",
              "The quokka parcel is sealed in bay 9, marker ZQX-991.")]
RIGHT = [turn("Where is the Quokka parcel",
              "Sealed in Bay-4! Marker ZQX-991, nothing booked.")]

class FrontierEval3(unittest.TestCase):
    def test_pinned_expected_catches_wrong_reply_and_clears(self):
        me = me_with(WRONG)
        self.assertEqual(app.frontier_eval_suite(me, now=NOW)["verdict"],
                         "pass")  # structural only, before pin
        out = app.frontier_eval_pin(
            me, "where is the quokka parcel?",
            [{"op": "contains", "value": "bay 4"},
             {"op": "not_contains", "value": "bay 9"},
             {"op": "tool", "value": "quokka.answer"}])
        self.assertTrue(out["ok"])
        self.assertTrue(out["id"].startswith("pin-"))
        # prompt text itself is never stored
        self.assertNotIn("where is the quokka", str(me["eval_pins"]))
        pin = app.frontier_eval_pinned(me)
        self.assertEqual(pin["verdict"], "fail")
        self.assertEqual(pin["failing"], 1)
        run = app.frontier_eval_run(me, now=NOW)
        self.assertEqual(run["verdict"], "fail")
        ids = [r["id"] for r in me["eval_regressions"]]
        self.assertIn("pinned-evals", ids)
        self.assertIn(out["id"], ids)
        # expected + reply text never leak into verdict/regression
        for blob in (str(pin), str(run), str(me["eval_regressions"]),
                     str(app.frontier_brief(me, now=NOW))):
            self.assertNotIn("bay 4", blob.lower())
            self.assertNotIn("ZQX-991", blob)
        first = copy.deepcopy(me["eval_regressions"])
        app.frontier_eval_run(me, now=NOW)
        self.assertEqual(me["eval_regressions"], first)  # deduped
        # a later correct reply does not erase the wrong recorded
        # one; fixing history clears the regression
        me["chats"][0]["messages"] = WRONG + RIGHT
        self.assertEqual(app.frontier_eval_pinned(me)["verdict"],
                         "fail")
        me["chats"][0]["messages"] = RIGHT
        me["chat"] = RIGHT
        run = app.frontier_eval_run(me, now=NOW)
        self.assertEqual(run["pinned"]["verdict"], "pass")
        self.assertEqual(run["verdict"], "pass")
        self.assertEqual(me["eval_regressions"], [])

    def test_unmatched_pin_is_insufficient_never_pass(self):
        me = me_with(RIGHT)
        app.frontier_eval_pin(me, "when does the wombat crate land?",
                              [{"op": "contains", "value": "Thursday"}])
        pin = app.frontier_eval_pinned(me)
        self.assertEqual(pin["verdict"], "insufficient")
        self.assertEqual(pin["unmatched"], 1)
        suite = app.frontier_eval_suite(me, now=NOW)
        self.assertEqual(suite["verdict"], "insufficient")
        run = app.frontier_eval_run(me, now=NOW)
        self.assertEqual(run["verdict"], "insufficient")
        self.assertEqual(me["eval_regressions"], [])  # not a failure
        st = app.frontier_eval_status(me)
        self.assertEqual(st["pinned"]["unmatched"], 1)
        self.assertFalse(st["live"])
        # no pins at all: suite behaviour unchanged from eval2
        me2 = me_with(RIGHT)
        self.assertEqual(app.frontier_eval_pinned(me2)["verdict"],
                         "insufficient")
        self.assertEqual(app.frontier_eval_suite(me2, now=NOW)
                         ["verdict"], "pass")

    def test_assertion_ops_generic(self):
        me = me_with([turn("summarise the otter ledger",
                           "Otter ledger: 12 entries, balanced.",
                           tool="otter.sum")])
        app.frontier_eval_pin(
            me, "summarise the otter ledger",
            [{"op": "starts_with", "value": "otter ledger"},
             {"op": "ends_with", "value": "balanced"},
             {"op": "contains", "value": "12 entries"},
             {"op": "min_words", "value": 3},
             {"op": "max_words", "value": 20},
             {"op": "tool", "value": "otter.sum"}])
        self.assertEqual(app.frontier_eval_pinned(me)["verdict"],
                         "pass")
        # exact-match pin, case/punctuation-insensitive
        app.frontier_eval_pin(
            me, "summarise the otter ledger",
            [{"op": "equals",
              "value": "otter ledger 12 entries balanced"}])
        self.assertEqual(app.frontier_eval_pinned(me)["verdict"],
                         "pass")
        self.assertEqual(len(me["eval_pins"]), 1)  # replaced
        app.frontier_eval_pin(
            me, "summarise the otter ledger",
            [{"op": "max_words", "value": 2}])
        pin = app.frontier_eval_pinned(me)
        self.assertEqual(pin["verdict"], "fail")
        self.assertIn("pinned:assertion_0:max_words",
                      pin["cases"][0]["failures"])

    def test_chat_pin_unpin_and_run_surface(self):
        me = me_with(WRONG)
        reply, tool = app.delegate_chat(
            me,
            "pin eval: where is the quokka parcel? => "
            "contains: bay 4; not contains: bay 9",
            "pin eval: where is the quokka parcel? => "
            "contains: bay 4; not contains: bay 9")
        self.assertEqual(tool, "frontier.eval")
        self.assertIn("pin-", reply)
        self.assertIn("fail", reply.lower())
        self.assertNotIn("bay 4", reply.lower())
        reply, _ = app.delegate_chat(me, "pinned evals",
                                     "pinned evals")
        self.assertIn("contains", reply)
        self.assertNotIn("bay 4", reply.lower())
        reply, _ = app.delegate_chat(me, "run pinned evals",
                                     "run pinned evals")
        self.assertIn("fail", reply.lower())
        self.assertIn("not live", reply.lower())
        self.assertTrue(me["eval_regressions"])
        pin_id = me["eval_pins"][0]["id"]
        reply, _ = app.delegate_chat(me, "unpin eval " + pin_id,
                                     "unpin eval " + pin_id)
        self.assertIn("unpinned", reply.lower())
        self.assertEqual(me["eval_pins"], [])
        run = app.frontier_eval_run(me, now=NOW)
        self.assertEqual(run["verdict"], "pass")
        # pin last reply convenience
        reply, _ = app.delegate_chat(
            me, "pin last reply: contains: sealed",
            "pin last reply: contains: sealed")
        self.assertIn("pass", reply.lower())
        self.assertEqual(len(me["eval_pins"]), 1)
        # garbage pin stores nothing
        reply, _ = app.delegate_chat(me, "pin eval: x => frobnicate",
                                     "pin eval: x => frobnicate")
        self.assertEqual(len(me["eval_pins"]), 1)

    def test_secret_and_bad_pins_refused_nothing_stored(self):
        me = me_with(RIGHT)
        for prompt, asserts in (
                ("key is sk-" + "q" * 30,
                 [{"op": "contains", "value": "x"}]),
                ("where?", [{"op": "contains",
                              "value": "sk-" + "q" * 30}]),
                ("where?", [{"op": "regex", "value": ".*"}]),
                ("where?", []),
                ("", [{"op": "contains", "value": "x"}]),
                ("where?", [{"op": "tool", "value": "bad tool!"}]),
                ("where?", [{"op": "min_words", "value": -1}])):
            out = app.frontier_eval_pin(me, prompt, asserts)
            self.assertFalse(out["ok"], (prompt, asserts))
        self.assertNotIn("eval_pins", me)
        self.assertNotIn("sk-", str(me))

    def test_forged_pins_fail_aggregate_and_sanitize_drops(self):
        me = me_with(RIGHT)
        app.frontier_eval_pin(me, "where is the quokka parcel?",
                              [{"op": "contains", "value": "bay 4"}])
        good = copy.deepcopy(me["eval_pins"][0])
        me["eval_pins"] = [good, "junk",
                           {"prompt_hash": "zz",
                            "assertions": [{"op": "contains",
                                            "value": "x"}]},
                           {"prompt_hash": "a" * 64,
                            "assertions": [{"op": "contains",
                                            "value": "sk-" + "w" * 30}]},
                           dict(good, assertions=[
                               {"op": "contains", "value": "bay 9"}])]
        pin = app.frontier_eval_pinned(me)
        self.assertEqual(pin["verdict"], "fail")
        self.assertGreaterEqual(pin["malformed"], 3)
        self.assertNotIn("sk-", str(pin))
        clean = app._sanitize_me(me)
        self.assertEqual(len(clean["eval_pins"]), 1)
        self.assertNotIn("sk-", str(clean["eval_pins"]))
        self.assertEqual(app.frontier_eval_pinned(clean)["verdict"],
                         "pass")
        for junk in ({"eval_pins": "nope"}, {"eval_pins": [42]},
                     {}, None):
            pin = app.frontier_eval_pinned(junk)
            self.assertIn(pin["verdict"], ("fail", "insufficient"))
            self.assertFalse(pin["live"])

    def test_pins_persist_through_sanitize_and_blank(self):
        blank = app._blank()
        self.assertEqual(blank["eval_pins"], [])
        self.assertIn("eval_pinned", blank)
        me = me_with(RIGHT)
        app.frontier_eval_pin(me, "where is the quokka parcel?",
                              [{"op": "contains", "value": "bay 4"}])
        app.frontier_eval_run(me, now=NOW)
        clean = app._sanitize_me(copy.deepcopy(me))
        self.assertEqual(len(clean["eval_pins"]), 1)
        self.assertEqual(clean["eval_pinned"]["verdict"], "pass")
        self.assertEqual(clean["eval_recorded"]["verdict"], "pass")
        self.assertEqual(app.frontier_eval_status(clean)
                         ["pinned"]["pins"], 1)
        # forged stored pinned summary is sanitised
        clean["eval_pinned"] = {"verdict": "pass", "pins": "x",
                                "failing": -3, "live": True,
                                "note": "sk-" + "v" * 30}
        st = app.frontier_eval_status(clean)
        self.assertFalse(st["live"])
        self.assertNotIn("sk-", str(st))

    def test_duplicate_turns_and_limit_named(self):
        me = me_with(RIGHT + RIGHT)
        app.frontier_eval_pin(me, "where is the quokka parcel?",
                              [{"op": "contains", "value": "bay 4"}])
        pin = app.frontier_eval_pinned(me)
        self.assertEqual(pin["verdict"], "pass")
        self.assertEqual(pin["cases"][0]["matched_turns"], 1)
        many = [turn("q%d" % i, "answer %d" % i) for i in range(30)]
        me = me_with(many)
        app.frontier_eval_pin(me, "q0",
                              [{"op": "contains", "value": "answer 0"}])
        pin = app.frontier_eval_pinned(me, limit=10)
        self.assertEqual(pin["truncated"], 20)
        self.assertEqual(pin["verdict"], "insufficient")

if __name__ == "__main__":
    unittest.main()
