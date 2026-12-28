import hashlib, importlib.util, json, pathlib, sys, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import app  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "operator_tool", ROOT / "tools" / "operator.py")
op = importlib.util.module_from_spec(spec)
spec.loader.exec_module(op)

HEAD = "a" * 40
BASE = "https://devon-canary-camdj.sprites.app"


def health(**kw):
    h = {"ok": True, "mock": False, "build_sha": HEAD,
         "build_exact": True, "connector": "gateway-cached",
         "model_key": False, "day": "today-board-v42-doors27",
         "proof": "proof-drawer-v1", "brain": "fallback",
         "rehearsal": "rehearsal-recorder-v1",
         "operator": "operator-runbook-v2-brain-stage",
         "submission": "submission-rehearsal-v2-brain-stage", "entry": "entry-readiness-v1",
         "brain_fallback": "brain-fallback-measurement-v1", "brain_chain": ["gemini", "groq"],
         "submission": "submission-rehearsal-v2-brain-stage", "brain_fallback": "brain-fallback-measurement-v1", "brain_chain": ["gemini", "groq"], "brain_operator": "brain-operator-stage-v1", "evidence_bundle": "evidence-bundle-v1", "doors": "doors-v27-coding-design-research-money-health-life",
         "build_stamp": "configured",
         "automation": "automation-wake-v1",
         "brain_contract": "brain-seam-contract-v1",
         "onboarding": "onboarding_v1", "judge_run": "judge-run-v1",
         "seed": "seed-honesty-v1", "demo_script": "demo-script-v1",
         "a11y": "mobile-a11y-v1"}
    h.update(kw)
    return h


class Resp:
    def __init__(self, obj, url):
        self._b = json.dumps(obj).encode()
        self._url = url

    def read(self, n=-1):
        return self._b

    def geturl(self):
        return self._url

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def opener_for(h):
    def opener(req, timeout=30):
        return Resp(h, req.full_url)
    return opener


SCHEMAS = {"live_walk": "devon-live-walk/1",
           "demo_evidence": "devon-demo-evidence/1",
           "rehearse": "devon-rehearsal/1",
           "brain_measure": "devon-brain-measure/1"}

LEGS = {"gemini": {"model": "gemini-2.5-flash",
                   "chain_attempted": ["gemini"],
                   "latency_ms": 10, "age_s": 5, "seq": 1,
                   "usage": {"prompt_tokens": 1,
                             "completion_tokens": 1}},
        "groq": {"model": "openai/gpt-oss-120b",
                 "chain_attempted": ["gemini", "groq"],
                 "latency_ms": 10, "age_s": 5, "seq": 2,
                 "usage": {"prompt_tokens": 1,
                           "completion_tokens": 1}}}


def stage(name="live_walk", verdict="pass", blockers=None, ready=True,
          base=BASE, build=HEAD, beats=None, legs=None):
    if name == "brain_measure":
        legs = LEGS if legs is None else legs
        r = {"schema": SCHEMAS[name], "verdict": verdict,
             "checks": [{"check": n,
                         "pass": verdict in ("pass",) or not (
                             verdict.startswith("blocked_brain")
                             or verdict.startswith(
                                 "blocked_fallback"))}
                        for n in ("chain_order_gemini_groq",
                                  "legs_structure_fresh",
                                  "live_consistency",
                                  "blocker_consistency",
                                  "state_surface",
                                  "stamp_stable_after_checks")],
             "demo_blockers": blockers or [],
             "demo_ready": ready and not blockers
             and verdict == "pass",
             "legs": legs, "legs_present": sorted(legs),
             "brain_live": bool(legs), "scope": "guest",
             "host_class": "pinned_live" if "sprites.app" in base
             else "local" if "127.0.0.1" in base
             else "unverified_host",
             "live_proven": verdict == "pass"
             and "sprites.app" in base,
             "local_proven": verdict == "pass"
             and "127.0.0.1" in base,
             "base": base, "expected_build": build,
             "health": {"ok": True, "mock": False,
                        "build_sha": build, "build_exact": True,
                        "day": "today-board-v42-doors27",
                        "brain_chain": ["gemini", "groq"],
                        "brain_operator":
                            "brain-operator-stage-v1",
                        "evidence_bundle":
                            "evidence-bundle-v1",
                        "doors":
                            "doors-v27-coding-design-research-money-health-life"}}
        # blocked brain verdicts still have all checks passing
        if verdict.startswith("blocked_"):
            for c in r["checks"]:
                c["pass"] = True
        r["receipt_sha256"] = hashlib.sha256(json.dumps(
            r, sort_keys=True).encode()).hexdigest()
        return r
    r = {"schema": SCHEMAS[name], "verdict": verdict,
         "beats": beats if beats is not None else
         [{"beat": "b%d" % i, "pass": verdict == "pass"}
          for i in range({"live_walk": 15, "demo_evidence": 10,
                          "rehearse": 10}[name])],
         "demo_blockers": blockers or [],
         "demo_ready": ready and not blockers and verdict == "pass",
         "judge_progress": "5/5" if name == "rehearse" else None,
         "base": base, "expected_build": build,
         "health": {"ok": True, "mock": False, "build_sha": build,
                    "build_exact": True,
                    "day": "today-board-v42-doors27"}}
    r["receipt_sha256"] = hashlib.sha256(json.dumps(
        r, sort_keys=True).encode()).hexdigest()
    return r


def all_stages(**kw):
    return {n: (lambda n=n, kw=kw: stage(name=n, **kw)) for n in op.STAGES}


class OperatorGate(unittest.TestCase):
    def test_blocked_stamp_zero_stages(self):
        ran = []
        fns = {n: (lambda n=n: ran.append(n) or stage())
               for n in op.STAGES}
        r = op.run_operator(BASE, HEAD,
                            opener=opener_for(health(build_sha="b" * 40)),
                            stage_fns=fns)
        self.assertEqual(r["verdict"], "blocked_build_stamp")
        self.assertEqual(ran, [])
        self.assertTrue(all(s["verdict"] == "not_run"
                            for s in r["stages"]))
        self.assertFalse(r["live_proven"])
        self.assertFalse(r["demo_ready"])

    def test_unreachable_zero_stages(self):
        def boom(req, timeout=30):
            raise OSError("down")
        r = op.run_operator(BASE, HEAD, opener=boom,
                            stage_fns=all_stages())
        self.assertEqual(r["verdict"], "unreachable")
        self.assertTrue(all(s["verdict"] == "not_run"
                            for s in r["stages"]))

    def test_pass_with_blockers_not_demo_ready(self):
        r = op.run_operator(
            BASE, HEAD, opener=opener_for(health()),
            stage_fns=all_stages(blockers=["proactive_automation_not_recorded"]))
        self.assertEqual(r["verdict"], "pass")
        self.assertTrue(r["live_proven"])
        self.assertFalse(r["demo_ready"])
        self.assertEqual(r["demo_blockers"],
                         ["proactive_automation_not_recorded"])

    def test_pass_ready(self):
        r = op.run_operator(BASE, HEAD, opener=opener_for(health()),
                            stage_fns=all_stages())
        self.assertEqual(r["verdict"], "pass")
        self.assertTrue(r["demo_ready"])
        self.assertTrue(r["stamp_stable_after_stages"])
        self.assertNotIn("session", json.dumps(r))

    def test_stage_fail_aggregate_fail(self):
        fns = all_stages()
        fns["rehearse"] = lambda: stage(name="rehearse", verdict="fail", ready=False)
        r = op.run_operator(BASE, HEAD, opener=opener_for(health()),
                            stage_fns=fns)
        self.assertEqual(r["verdict"], "fail")
        self.assertFalse(r["live_proven"])
        self.assertFalse(r["demo_ready"])

    def test_stage_wrong_build_never_counts(self):
        fns = all_stages()
        fns["live_walk"] = lambda: stage(build="c" * 40)
        r = op.run_operator(BASE, HEAD, opener=opener_for(health()),
                            stage_fns=fns)
        self.assertEqual(r["verdict"], "fail")

    def test_unverified_host_neither_proven(self):
        base = "https://example.com"
        r = op.run_operator(base, HEAD, opener=opener_for(health()),
                            stage_fns=all_stages(base=base))
        # Brain stage pass is pinned/local only: unverified
        # host can never aggregate-pass.
        self.assertEqual(r["verdict"], "fail")
        self.assertEqual(r["host_class"], "unverified_host")
        self.assertFalse(r["live_proven"])
        self.assertFalse(r["local_proven"])

    def test_bad_inputs(self):
        for base, build in [(BASE, "abc"), ("http://example.com", HEAD),
                            (BASE + "/path", HEAD),
                            ("https://u:p@example.com", HEAD)]:
            with self.assertRaises(ValueError):
                op.run_operator(base, build, opener=opener_for(health()))

    def test_checklist_runs_nothing(self):
        self.assertEqual(op.main(["--checklist"]), 0)
        text = "\n".join(op.CHECKLIST)
        self.assertIn("DEVON_BUILD_SHA", text)
        self.assertIn("never deploys", text)

    def test_lying_stage_never_counts(self):
        fns = all_stages()
        fns["rehearse"] = lambda: stage(
            name="rehearse", beats=[{"beat": "b", "pass": False}])
        r = op.run_operator(BASE, HEAD, opener=opener_for(health()),
                            stage_fns=fns)
        self.assertEqual(r["verdict"], "fail")
        self.assertFalse(r["demo_ready"])
        self.assertFalse(r["live_proven"])

    def test_malformed_blockers_stage_fail_receipt(self):
        fns = all_stages()
        bad = stage(name="demo_evidence")
        bad["demo_blockers"] = 123
        bad["receipt_sha256"] = hashlib.sha256(json.dumps(
            {k: v for k, v in bad.items() if k != "receipt_sha256"},
            sort_keys=True).encode()).hexdigest()
        fns["demo_evidence"] = lambda: bad
        r = op.run_operator(BASE, HEAD, opener=opener_for(health()),
                            stage_fns=fns)
        self.assertEqual(r["verdict"], "fail")
        self.assertIn("receipt_sha256", r)

    def test_gate_subset_blocked_zero_stages(self):
        h = health()
        del h["proof"]
        ran = []
        fns = {n: (lambda n=n: ran.append(n) or stage(name=n))
               for n in op.STAGES}
        r = op.run_operator(BASE, HEAD, opener=opener_for(h),
                            stage_fns=fns)
        self.assertEqual(r["verdict"], "blocked_build_stamp")
        self.assertEqual(ran, [])

    def test_surface_and_chat_no_mutation(self):
        s = app._operator_surface(app._blank(), False)
        self.assertEqual(s["version"], "operator-runbook-v2-brain-stage")
        self.assertFalse(s["ran_in_app"])
        self.assertIn("tools/operator.py", s["one_command"])
        d = app.chat("operator runbook")
        self.assertEqual(d["tool"], "demo.operator")
        self.assertEqual(d["state"]["operator"]["version"],
                         "operator-runbook-v2-brain-stage")
        self.assertIn("brain_not_live",
                      d["state"]["operator"]["blockers"])
        self.assertFalse(d["state"]["operator"]["demo_ready"])


if __name__ == "__main__":
    unittest.main()
