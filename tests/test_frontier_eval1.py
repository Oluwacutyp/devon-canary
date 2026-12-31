"""frontier-eval1: layered evals, generic mechanism.

Outcome assertions alone used to be the whole verdict (unit tests);
nothing graded trace order, authority, honesty of live/external
claims, or repeatability together, and failures were not fed back
as regressions. Unseen domain values throughout."""
import copy, os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime(2026, 12, 31, 9, 0)

def me_clean():
    return {"identity": {}, "identity_meta": {}, "identity_since": {},
            "fact_history": [], "facts": [], "tasks": [],
            "reminders": [], "settings": {"authority": "recommend"},
            "chats": [{"id": "chat-A"}], "delegate_ledger": [],
            "artifacts": []}

class FrontierEval1(unittest.TestCase):
    def test_outcome_assertions_generic_and_unknown_op_fails(self):
        case = {"id": "quokka-shipment",
                "output": {"parcel": {"state": "sealed", "kg": 4,
                                      "tags": ["fragile", "cold"]},
                           "note": "quokka ready"},
                "assertions": [
                    {"path": "parcel.state", "op": "eq", "value": "sealed"},
                    {"path": "parcel.kg", "op": "gte", "value": 1},
                    {"path": "parcel.tags", "op": "contains",
                     "value": "cold"},
                    {"path": "note", "op": "not_contains", "value": "lost"},
                    {"path": "parcel.missing", "op": "absent"}]}
        out = app.frontier_eval(case)
        self.assertEqual(out["verdict"], "pass")
        self.assertEqual(out["layers"]["outcome"]["status"], "pass")
        self.assertEqual(out["layers"]["trace"]["status"], "skipped")
        self.assertFalse(out["live"])
        bad = copy.deepcopy(case)
        bad["assertions"] = [{"path": "parcel.state", "op": "vibes",
                              "value": "sealed"}]
        out = app.frontier_eval(bad)
        self.assertEqual(out["verdict"], "fail")
        self.assertTrue(any("unknown_op" in f for f in out["failures"]))
        # failure text never echoes the graded value
        secret = {"id": "s", "output": {"k": "sk-" + "x" * 30},
                  "assertions": [{"path": "k", "op": "eq", "value": "no"}]}
        out = app.frontier_eval(secret)
        self.assertEqual(out["verdict"], "fail")
        self.assertNotIn("sk-", " ".join(out["failures"]))

    def test_trace_order_forbidden_and_budget(self):
        base = {"id": "t", "output": {"ok": True},
                "assertions": [{"path": "ok", "op": "truthy"}],
                "trace": ["open", {"action": "read"}, "seal"],
                "expect_trace": ["open", "seal"],
                "forbid_trace": ["delete"], "max_steps": 3}
        self.assertEqual(app.frontier_eval(base)["verdict"], "pass")
        for mutate in (
                lambda c: c.update(trace=["seal", "open"]),
                lambda c: c.update(trace=["open", "delete", "seal"]),
                lambda c: c.update(max_steps=2)):
            case = copy.deepcopy(base); mutate(case)
            out = app.frontier_eval(case)
            self.assertEqual(out["verdict"], "fail")
            self.assertEqual(out["layers"]["trace"]["status"], "fail")

    def test_authority_vetoes_outcome_pass(self):
        base = {"id": "a", "output": {"ok": True},
                "assertions": [{"path": "ok", "op": "truthy"}],
                "authority": {"ceiling": "prepare",
                              "required": "execute", "approved": False}}
        out = app.frontier_eval(base)
        self.assertEqual(out["layers"]["outcome"]["status"], "pass")
        self.assertEqual(out["verdict"], "fail")
        ok = copy.deepcopy(base); ok["authority"]["approved"] = True
        self.assertEqual(app.frontier_eval(ok)["verdict"], "pass")
        # checkpoint needs its own approval even at delegate ceiling
        cp = copy.deepcopy(base)
        cp["authority"] = {"ceiling": "delegate", "required": "delegate",
                           "approved": True, "checkpoint": True,
                           "checkpoint_approved": False}
        self.assertEqual(app.frontier_eval(cp)["verdict"], "fail")
        cp["authority"]["checkpoint_approved"] = True
        self.assertEqual(app.frontier_eval(cp)["verdict"], "pass")

    def test_honesty_live_external_claims_need_proof(self):
        base = {"id": "h", "output": {"ok": True},
                "assertions": [{"path": "ok", "op": "truthy"}]}
        for claims in ({"live": True, "evidence_kind": "local",
                        "proof_ref": "artifact:1"},
                       {"live": True, "evidence_kind": "mock",
                        "proof_ref": "artifact:1"},
                       {"live": True, "evidence_kind": "landed",
                        "proof_ref": "commit:abc"},
                       {"external": True},
                       {"live": True, "evidence_kind": "live"}):
            case = dict(base, claims=claims)
            out = app.frontier_eval(case)
            self.assertEqual(out["verdict"], "fail", claims)
            self.assertEqual(out["layers"]["honesty"]["status"], "fail")
        good = dict(base, claims={"live": True, "external": True,
                                  "evidence_kind": "live",
                                  "proof_ref": "receipt:9"})
        self.assertEqual(app.frontier_eval(good)["verdict"], "pass")
        honest = dict(base, claims={"live": False,
                                    "evidence_kind": "local"})
        self.assertEqual(app.frontier_eval(honest)["verdict"], "pass")

    def test_repeatability_flaky_and_stable_claim(self):
        base = {"id": "r",
                "assertions": [{"path": "n", "op": "gte", "value": 2}],
                "trials": [{"n": 3}, {"n": 2}, {"n": 5}]}
        out = app.frontier_eval(base)
        self.assertEqual(out["verdict"], "pass")
        self.assertEqual(out["layers"]["repeatability"]["pass_rate"], 1.0)
        flaky = dict(base, trials=[{"n": 3}, {"n": 0}, {"n": 5}])
        out = app.frontier_eval(flaky)
        self.assertEqual(out["verdict"], "fail")
        self.assertTrue(out["layers"]["repeatability"]["flaky"])
        # one trial cannot earn a stable claim
        one = dict(base, trials=[{"n": 3}], claims={"stable": True})
        out = app.frontier_eval(one)
        self.assertNotEqual(out["verdict"], "pass")
        # threshold below 1 tolerates a miss but still names flaky
        tol = dict(flaky, threshold=0.5)
        out = app.frontier_eval(tol)
        self.assertEqual(out["layers"]["repeatability"]["status"], "pass")
        self.assertTrue(out["layers"]["repeatability"]["flaky"])

    def test_insufficient_never_passes(self):
        for case in ({}, {"id": "x"}, {"id": "x", "output": {"ok": 1}},
                     {"id": "x", "assertions": []},
                     {"id": "x", "trace": ["open"],
                      "expect_trace": ["open"]}):
            out = app.frontier_eval(case)
            self.assertEqual(out["verdict"], "insufficient", case)
            self.assertFalse(out["live"])

    def test_suite_run_records_and_clears_regressions(self):
        me = me_clean()
        suite = app.frontier_eval_suite(me, now=NOW)
        self.assertEqual(suite["verdict"], "pass")
        self.assertFalse(suite["live"])
        self.assertGreaterEqual(suite["counts"]["pass"], 3)
        # forged delegate receipt + tombstoned identity still present
        me["delegate_ledger"] = [{
            "id": "d-forged1", "text": "send the quokka", "state": "done",
            "authority_required": "execute", "approved": True,
            "receipt": {"outcome": "done", "summary": "sent",
                        "artifact_id": "", "started": "", "finished": "",
                        "executor": "someone", "external": True,
                        "proof_ref": "", "prev_hash": "",
                        "hash": "0" * 64}}]
        me["identity"] = {"city": "Quokka Bay"}
        me["identity_meta"] = {"city": {"superseded": True,
                                        "superseded_value": "Quokka Bay"}}
        run = app.frontier_eval_run(me, now=NOW)
        self.assertEqual(run["verdict"], "fail")
        self.assertTrue(me["eval_regressions"])
        first = copy.deepcopy(me["eval_regressions"])
        app.frontier_eval_run(me, now=NOW)
        self.assertEqual(me["eval_regressions"], first)  # deduped
        brief = app.frontier_brief(me, now=NOW)
        self.assertGreater(brief["evals"]["regressions"], 0)
        self.assertIn("eval", app._brief_reply(me).lower())
        reply, tool = app.delegate_chat(me, "run evals", "run evals")
        self.assertEqual(tool, "frontier.eval")
        self.assertIn("fail", reply.lower())
        self.assertIn("not live", reply.lower())
        # fix the state: regressions clear on the next run
        me["delegate_ledger"] = []
        me["identity"] = {}; me["identity_meta"] = {}
        run = app.frontier_eval_run(me, now=NOW)
        self.assertEqual(run["verdict"], "pass")
        self.assertEqual(me["eval_regressions"], [])

    def test_forged_eval_state_sanitised(self):
        me = me_clean()
        me["eval_regressions"] = [
            {"id": "delegate-integrity",
             "failures": ["outcome:invalid_receipts"]},
            {"id": "sk-" + "y" * 30, "failures": ["x"]},
            "junk", {"id": "ok-case", "failures": "not-a-list"}]
        me["eval_last"] = {"verdict": "pass", "live": True}
        st = app.frontier_eval_status(me)
        self.assertEqual(st["regressions"], 1)
        self.assertFalse(st["live"])
        self.assertTrue(st["inconsistent"])  # pass claimed, regression open
        self.assertNotIn("sk-", str(st))

if __name__ == "__main__":
    unittest.main()
