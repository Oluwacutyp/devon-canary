import copy, hashlib, importlib.util, json, pathlib, sys, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import app  # noqa: E402
from test_operator import BASE, HEAD, LEGS, all_stages, health, opener_for, stage  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "operator_tool2", ROOT / "tools" / "operator.py")
op = importlib.util.module_from_spec(spec)
spec.loader.exec_module(op)
spec2 = importlib.util.spec_from_file_location(
    "submission_tool2", ROOT / "tools" / "submission_rehearsal.py")
sr = importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(sr)


def brain_stage(verdict, legs, blockers):
    return lambda: stage(name="brain_measure", verdict=verdict,
                         legs=legs, blockers=blockers, ready=False)


class BrainOperatorStage(unittest.TestCase):
    def run_op(self, fns):
        return op.run_operator(BASE, HEAD,
                               opener=opener_for(health()),
                               stage_fns=fns)

    def test_both_legs_pass_demo_ready(self):
        r = self.run_op(all_stages())
        self.assertEqual(r["verdict"], "pass")
        self.assertTrue(r["demo_ready"])
        brain = r["stages"][3]
        self.assertEqual(brain["brain_legs"], ["gemini", "groq"])
        self.assertEqual(brain["beats_total"], 6)

    def test_no_legs_blocked_brain_not_live(self):
        fns = all_stages()
        fns["brain_measure"] = brain_stage(
            "blocked_brain_not_live", {}, ["brain_not_live"])
        r = self.run_op(fns)
        self.assertEqual(r["verdict"], "blocked_brain_not_live")
        self.assertFalse(r["demo_ready"])
        self.assertFalse(r["live_proven"])
        self.assertIn("brain_not_live", r["demo_blockers"])

    def test_one_leg_blocked_fallback_not_proven(self):
        fns = all_stages()
        fns["brain_measure"] = brain_stage(
            "blocked_fallback_not_proven",
            {"gemini": LEGS["gemini"]},
            ["brain_fallback_not_proven"])
        r = self.run_op(fns)
        self.assertEqual(r["verdict"],
                         "blocked_fallback_not_proven")
        self.assertFalse(r["demo_ready"])
        self.assertIn("brain_fallback_not_proven",
                      r["demo_blockers"])

    def test_one_leg_dressed_as_pass_never_counts(self):
        fns = all_stages()
        fns["brain_measure"] = lambda: stage(
            name="brain_measure", verdict="pass",
            legs={"gemini": LEGS["gemini"]})
        r = self.run_op(fns)
        self.assertEqual(r["verdict"], "fail")
        self.assertFalse(r["demo_ready"])

    def test_swapped_chain_leg_never_counts(self):
        legs = copy.deepcopy(LEGS)
        legs["groq"]["chain_attempted"] = ["groq"]
        fns = all_stages()
        fns["brain_measure"] = lambda: stage(
            name="brain_measure", verdict="pass", legs=legs)
        self.assertEqual(self.run_op(fns)["verdict"], "fail")

    def test_blocked_stamp_zero_stages_incl_brain(self):
        ran = []
        fns = {n: (lambda n=n: ran.append(n) or stage(name=n))
               for n in op.STAGES}
        r = op.run_operator(BASE, HEAD,
                            opener=opener_for(
                                health(build_sha="b" * 40)),
                            stage_fns=fns)
        self.assertEqual(r["verdict"], "blocked_build_stamp")
        self.assertEqual(ran, [])
        self.assertEqual(len(r["stages"]), 4)

    def test_proof_drawer_fallback_blocker(self):
        me = app._blank()
        me["scope_id"] = "guest:test"
        pf = app._proof_drawer(me)
        self.assertIn("brain_not_live", pf["blockers"])
        self.assertNotIn("brain_fallback_not_proven",
                         pf["blockers"])

    def test_operator_surface_stages(self):
        s = app._operator_surface(app._blank(), False)
        self.assertEqual(s["stages"], ["live_walk",
                                       "demo_evidence",
                                       "rehearse",
                                       "brain_measure"])
        self.assertEqual(s["version"],
                         "operator-runbook-v2-brain-stage")

    def test_submission_brain_blocked_verdict(self):
        from test_submission_rehearsal import filled, operator
        p, r = filled()
        out = sr.run_rehearsal(
            HEAD, operator(blockers=["brain_not_live"],
                           verdict="blocked_brain_not_live"),
            p, r, opener=opener_for(health()))
        self.assertIn(out["verdict"],
                      ("blocked_brain_not_live", "fail"))
        self.assertFalse(out["rehearsal_ready"])
        self.assertFalse(out["submit_allowed"])


    def test_groq_only_drawer_blocker(self):
        old = app.MOCK
        app.MOCK = False
        self.addCleanup(setattr, app, "MOCK", old)
        me = app._sanitize_me(app._blank(), "guest:test")
        import hashlib as _h
        app.record_brain_provider_receipt(
            me, "groq", "openai/gpt-oss-120b",
            ["gemini", "groq"], 10,
            {"prompt_tokens": 1, "completion_tokens": 1},
            _h.sha256(b"x").hexdigest(), True, 1000)
        pf = app._proof_drawer(me)
        self.assertTrue(pf["brain"]["live"])
        self.assertFalse(pf["brain"]["measurement"]
                         ["fallback_proven"])
        self.assertIn("brain_fallback_not_proven", pf["blockers"])

    def test_scope_mismatch_never_counts(self):
        fns = all_stages()
        bad = stage(name="brain_measure", verdict="pass")
        bad["scope"] = "owner"
        bad["receipt_sha256"] = hashlib.sha256(json.dumps(
            {k: v for k, v in bad.items()
             if k != "receipt_sha256"},
            sort_keys=True).encode()).hexdigest()
        fns["brain_measure"] = lambda: bad
        self.assertEqual(self.run_op(fns)["verdict"], "fail")

    def test_junk_legs_never_count(self):
        legs = copy.deepcopy(LEGS)
        legs["groq"]["model"] = "gemini-2.5-flash"
        legs["groq"]["seq"] = 1
        legs["gemini"]["usage"] = {"prompt_tokens": 0,
                                   "completion_tokens": 0}
        fns = all_stages()
        fns["brain_measure"] = lambda: stage(
            name="brain_measure", verdict="pass", legs=legs)
        self.assertEqual(self.run_op(fns)["verdict"], "fail")

    def test_real_blocked_brain_receipt_propagates(self):
        fns = all_stages()
        receipt = {"schema": "devon-brain-measure/1",
                   "verdict": "blocked_build_stamp", "checks": [],
                   "legs": {}, "legs_present": [],
                   "brain_live": False, "scope": "not_measured",
                   "demo_blockers": [], "demo_ready": False,
                   "base": BASE, "expected_build": HEAD,
                   "health": {}}
        receipt["receipt_sha256"] = hashlib.sha256(json.dumps(
            receipt, sort_keys=True).encode()).hexdigest()
        fns["brain_measure"] = lambda: receipt
        r = self.run_op(fns)
        self.assertEqual(r["verdict"], "blocked_build_stamp")
        self.assertFalse(r["demo_ready"])


if __name__ == "__main__":
    unittest.main()
