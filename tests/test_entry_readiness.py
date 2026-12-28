import datetime, hashlib, importlib.util, json, pathlib, sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import app  # noqa: E402

HEAD = "a" * 40
BASE = "https://devon-canary-camdj.sprites.app"
PACKET = (ROOT / "docs/SUBMISSION-PACKET.md").read_text()
REHEARSAL = (ROOT / "docs/SUBMISSION-REHEARSAL.md").read_text()

def health(**kw):
    h = {"ok": True, "mock": False, "build_sha": HEAD,
         "build_exact": True, "build_stamp": "configured",
         "day": "today-board-v46-doors31",
         "operator": "operator-runbook-v2-brain-stage",
         "submission": "submission-rehearsal-v2-brain-stage",
         "entry": "entry-readiness-v1",
         "brain_fallback": "brain-fallback-measurement-v1",
         "brain_chain": ["gemini", "groq"],
         "brain_operator": "brain-operator-stage-v1", "evidence_bundle": "evidence-bundle-v1",
        "doors": "doors-v31-coding-design-research-money-health-life",
         "proof": "proof-drawer-v1",
         "automation": "automation-wake-v1",
         "brain_contract": "brain-seam-contract-v1",
         "onboarding": "onboarding_v1",
         "judge_run": "judge-run-v1", "seed": "seed-honesty-v1",
         "demo_script": "demo-script-v1",
         "a11y": "mobile-a11y-v1",
         "rehearsal": "rehearsal-recorder-v1",
         "brain": "live_model", "brain_live": True,
         "connector_fresh_at": "2026-12-30 00:00 UTC",
         "automation_configured": True,
         "connector": "gateway-cached", "connector_fresh": True,
         "model_key": True}
    h.update(kw); return h

class Resp:
    def __init__(self, obj, url):
        self._b = json.dumps(obj).encode(); self._url = url
    def read(self, n=-1): return self._b
    def geturl(self): return self._url
    def __enter__(self): return self
    def __exit__(self, *a): return False

def opener_for(h):
    def opener(req, timeout=30): return Resp(h, req.full_url)
    return opener

def operator(blockers=None, verdict="pass", base=BASE, at=None):
    blockers = blockers or []
    totals = {"live_walk": 15, "demo_evidence": 10,
              "rehearse": 10, "brain_measure": 6}
    stages = [{"stage": n, "verdict": verdict,
               "beats_pass": totals[n] if verdict == "pass" else 0,
               "beats_total": totals[n],
               "demo_blockers": list(blockers),
               "demo_ready": verdict == "pass" and not blockers,
               "judge_progress": "5/5" if n == "rehearse" else None,
               "receipt_sha256": "b" * 64,
               "brain_legs": ["gemini", "groq"]
               if n == "brain_measure" else None,
               "brain_scope": "guest"
               if n == "brain_measure" else None,
               "brain_leg_max_age_s": 5
               if n == "brain_measure" else None}
              for n in ("live_walk", "demo_evidence", "rehearse",
                        "brain_measure")]
    local = "127.0.0.1" in base
    r = {"schema": "devon-operator/1",
         "at": at or datetime.datetime.now(
             datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "base": base, "expected_build": HEAD, "health": health(),
         "wall_ms": 1, "run_nonce": "0" * 16,
         "honest": "SELF-REPORTED LOG", "stages": stages,
         "verdict": verdict,
         "stamp_stable_after_stages": verdict == "pass",
         "demo_blockers": list(blockers),
         "demo_ready": verdict == "pass" and not blockers,
         "host_class": "local" if local else "pinned_live",
         "local_proven": verdict == "pass" and local,
         "live_proven": verdict == "pass" and not local}
    r["receipt_sha256"] = hashlib.sha256(json.dumps(
        r, sort_keys=True).encode()).hexdigest()
    return r

def filled(packet=PACKET, rehearsal=REHEARSAL):
    packet = packet.replace("<FILL:exact-landed-main-full-40>", HEAD)
    packet = packet.replace("<FILL:test-count-at-packaged-head>", "200")
    rehearsal = rehearsal.replace("<FILL:exact-landed-main-full-40>", HEAD)
    rehearsal = rehearsal.replace(
        "<FILL:post-url-after-posting-tagging-flydotio>",
        "https://x.com/example/status/1")
    rehearsal = rehearsal.replace("<FILL:video-url-or-none>", "none")
    return packet, rehearsal

spec = importlib.util.spec_from_file_location(
    "entry_tool", ROOT / "tools" / "entry_readiness.py")
er = importlib.util.module_from_spec(spec)
spec.loader.exec_module(er)
ATTEST = list(er.ATTESTATIONS)
NOW = datetime.datetime(2026, 12, 30, tzinfo=datetime.timezone.utc)


def submission(**kw):
    checks = [{"check": n, "pass": True, "detail": "ok"}
              for n in (["operator_receipt_valid"] + ['no_unfilled_fill', 'packet_head_exact', 'packet_tests_filled', 'canonical_beats', 'deadline_and_hand_steps', 'post_draft_x', 'post_draft_bluesky', 'post_draft_linkedin', 'post_draft_reddit', 'form_title', 'form_description', 'form_code_live', 'form_post_url', 'form_video_url', 'no_secrets', 'tests_count_sane', 'no_overclaim']
                        + ["health_recheck_stable"])]
    r = {"schema": "devon-submission-rehearsal/1",
         "at": NOW.strftime("%Y-%m-%dT%H:%M:%SZ"),
         "base": BASE, "expected_build": HEAD,
         "health": {"ok": True, "mock": False, "build_sha": HEAD,
                    "build_exact": True,
                    "day": "today-board-v46-doors31",
                    "operator": "operator-runbook-v2-brain-stage",
                    "submission": "submission-rehearsal-v2-brain-stage",
                    "entry": "entry-readiness-v1",
         "brain_fallback": "brain-fallback-measurement-v1",
         "brain_chain": ["gemini", "groq"],
                    "brain_operator": "brain-operator-stage-v1", "evidence_bundle": "evidence-bundle-v1",
        "doors": "doors-v31-coding-design-research-money-health-life",
                    "connector": "gateway-cached", "model_key": True,
                    "brain": "live_model", "brain_live": True,
                    "connector_fresh": True,
                    "connector_fresh_at": "2026-12-30 00:00 UTC",
                    "automation_configured": True},
         "checks": checks, "checks_run": len(checks),
         "operator_verdict": "pass", "demo_blockers": [],
         "demo_ready": True, "verdict": "rehearsal_pass",
         "rehearsal_ready": True, "submit_allowed": False,
         "post_allowed": False, "live": False,
         "host_class": "pinned_live", "local_proven": False,
         "live_proven": True, "wall_ms": 1,
         "run_nonce": "0" * 16, "honest": "SELF-REPORTED LOG"}
    r.update(kw)
    r.pop("receipt_sha256", None)
    r["receipt_sha256"] = hashlib.sha256(json.dumps(
        r, sort_keys=True).encode()).hexdigest()
    return r


def run(op=None, sub=None, packet=None, rehearsal=None, **kw):
    p, r = filled()
    kw.setdefault("attestations", ATTEST)
    kw.setdefault("now", NOW)
    # operator fixture timestamps are real-now; align to NOW
    if op is None:
        op = operator(at=NOW.strftime("%Y-%m-%dT%H:%M:%SZ"))
    return er.run_entry(
        HEAD, op, sub if sub is not None else submission(),
        packet if packet is not None else p,
        rehearsal if rehearsal is not None else r,
        opener=opener_for(health()), **kw)


class EntryReadiness(unittest.TestCase):
    def test_entry_ready(self):
        out = run()
        self.assertEqual(out["verdict"], "entry_ready", out["checks"])
        self.assertTrue(out["entry_ready"])
        self.assertFalse(out["submit_allowed"])
        self.assertFalse(out["post_allowed"])
        self.assertFalse(out["live"])
        self.assertGreater(out["seconds_to_deadline"], 0)

    def test_blocked_stamp_zero_checks(self):
        p, r = filled()
        out = er.run_entry(
            HEAD, operator(), submission(), p, r,
            attestations=ATTEST, now=NOW,
            opener=opener_for(health(build_sha="c" * 40)))
        self.assertEqual(out["verdict"], "blocked_build_stamp")
        self.assertEqual(out["checks"], [])
        self.assertIsNone(out["demo_blockers"])

    def test_unreachable_and_redirect(self):
        p, r = filled()
        def boom(req, timeout=30):
            raise OSError("down")
        out = er.run_entry(HEAD, operator(), submission(), p, r,
                           attestations=ATTEST, now=NOW, opener=boom)
        self.assertEqual(out["verdict"], "unreachable")
        self.assertEqual(out["checks"], [])

    def test_missing_attestation_blocked(self):
        out = run(attestations=["entrant_confirmed"])
        self.assertEqual(out["verdict"], "blocked_attestation")
        self.assertIn("billing_confirmed",
                      out["missing_attestations"])
        self.assertFalse(out["entry_ready"])

    def test_deadline_blocked(self):
        late = datetime.datetime(2027, 1, 2, 8, 0,
                                 tzinfo=datetime.timezone.utc)
        op = operator(at=late.strftime("%Y-%m-%dT%H:%M:%SZ"))
        sub = submission(at=late.strftime("%Y-%m-%dT%H:%M:%SZ"))
        out = run(op=op, sub=sub, now=late)
        self.assertEqual(out["verdict"], "blocked_deadline")

    def test_lying_submission_hash_and_verdict(self):
        sub = submission()
        sub["verdict"] = "rehearsal_pass"
        sub["demo_blockers"] = ["brain_not_live"]  # hash now stale
        out = run(sub=sub)
        self.assertEqual(out["verdict"], "fail")
        sub2 = submission(verdict="blocked_demo_ready",
                          demo_ready=False, rehearsal_ready=False,
                          live_proven=False)
        self.assertEqual(run(sub=sub2)["verdict"], "fail")

    def test_stale_submission_and_operator(self):
        old = (NOW - datetime.timedelta(hours=2)).strftime(
            "%Y-%m-%dT%H:%M:%SZ")
        self.assertEqual(run(sub=submission(at=old))["verdict"],
                         "fail")
        self.assertEqual(run(op=operator(at=old))["verdict"], "fail")

    def test_submission_brain_dressing_refused(self):
        sub = submission()
        sub["health"] = dict(sub["health"], model_key=False,
                             connector="gateway-cached")
        sub.pop("receipt_sha256")
        sub["receipt_sha256"] = hashlib.sha256(json.dumps(
            sub, sort_keys=True).encode()).hexdigest()
        self.assertEqual(run(sub=sub)["verdict"], "fail")

    def test_host_laundering_refused(self):
        sub = submission(base="https://evil.example.com",
                         host_class="pinned_live")
        self.assertEqual(run(sub=sub)["verdict"], "fail")
        out = run(base="http://127.0.0.1:9")
        self.assertIn(out["verdict"],
                      ("blocked_host", "fail", "blocked_build_stamp"))
        self.assertFalse(out["entry_ready"])

    def test_offline_never_passes(self):
        out = run(offline=True)
        self.assertEqual(out["verdict"],
                         "blocked_health_unverified")
        self.assertFalse(out["live_proven"])

    def test_packet_fill_and_post_url(self):
        p, r = filled()
        out = run(packet=p.replace(HEAD, "<FILL:head>"))
        self.assertEqual(out["verdict"], "fail")
        out = run(rehearsal=r.replace(
            "https://x.com/example/status/1",
            "https://example.com/post"))
        self.assertEqual(out["verdict"], "fail")

    def test_blockers_named_not_ready(self):
        op = operator(blockers=["brain_not_live"],
                      at=NOW.strftime("%Y-%m-%dT%H:%M:%SZ"))
        out = run(op=op)
        self.assertFalse(out["entry_ready"])
        self.assertIn("brain_not_live", out["demo_blockers"] or [])


    def test_brain_connector_dressing_refused(self):
        p, r = filled()
        out = er.run_entry(
            HEAD, operator(at=NOW.strftime("%Y-%m-%dT%H:%M:%SZ")),
            submission(), p, r, attestations=ATTEST, now=NOW,
            opener=opener_for(health(
                brain="deterministic_fallback_no_model_key",
                brain_live=False, automation_configured=False,
                connector="banana")))
        self.assertEqual(out["verdict"], "fail")
        self.assertFalse(out["entry_ready"])

    def test_recheck_honesty_toctou(self):
        p, r = filled()
        calls = {"n": 0}
        def opener(req, timeout=30):
            calls["n"] += 1
            h = health() if calls["n"] == 1 else health(
                model_key=False, brain_live=False,
                connector="not-yet-discovered",
                connector_fresh=False, automation_configured=False)
            return Resp(h, req.full_url)
        out = er.run_entry(
            HEAD, operator(at=NOW.strftime("%Y-%m-%dT%H:%M:%SZ")),
            submission(), p, r, attestations=ATTEST, now=NOW,
            opener=opener)
        self.assertEqual(out["verdict"], "fail")

    def test_overclaim_and_tests_count(self):
        p, r = filled()
        bad = p.replace("- Tests: 200", "- Tests: 1") + \
            "\nPowered by a live LLM brain; connector is " \
            "fresh; automation is running; we've submitted.\n"
        self.assertEqual(run(packet=bad)["verdict"], "fail")

    def test_surface_and_chat(self):
        s = app._entry_surface(app._blank(), False)
        self.assertEqual(s["version"], "entry-readiness-v1")
        self.assertFalse(s["entry_ready"])
        self.assertFalse(s["submit_allowed"])
        self.assertFalse(s["ran_in_app"])
        # No app.chat here: discover-order shared-home pollution;
        # chat wiring asserted from source exact-phrase branch.
        src = (ROOT / "app.py").read_text()
        self.assertIn("entry readiness|show entry readiness", src)
        self.assertIn('"demo.entry"', src)

    def test_health_gate_fields(self):
        src = (ROOT / "app.py").read_text()
        self.assertIn('"day": "today-board-v46-doors31"', src)
        self.assertIn('"entry": "entry-readiness-v1"', src)
        for name in ("live_walk", "demo_evidence", "rehearse",
                     "operator", "submission_rehearsal",
                     "entry_readiness"):
            text = (ROOT / "tools" / (name + ".py")).read_text()
            self.assertIn("today-board-v46-doors31", text, name)


if __name__ == "__main__":
    unittest.main()
