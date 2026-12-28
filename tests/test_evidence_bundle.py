import datetime, hashlib, importlib.util, json, pathlib, sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import app  # noqa: E402

HEAD = "a" * 40
BASE = "https://devon-canary-camdj.sprites.app"
NOW = datetime.datetime(2026, 12, 30, tzinfo=datetime.timezone.utc)
AT = NOW.strftime("%Y-%m-%dT%H:%M:%SZ")


def health(**kw):
    h = {"ok": True, "mock": False, "build_sha": HEAD,
         "build_exact": True, "build_stamp": "configured",
         "day": "today-board-v15-doors-evidence",
         "operator": "operator-runbook-v2-brain-stage",
         "submission": "submission-rehearsal-v2-brain-stage",
         "entry": "entry-readiness-v1",
         "brain_fallback": "brain-fallback-measurement-v1",
         "brain_chain": ["gemini", "groq"],
         "brain_operator": "brain-operator-stage-v1",
         "evidence_bundle": "evidence-bundle-v1", "doors": "doors-v1-research-money-health-life",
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


def seal(r):
    r.pop("receipt_sha256", None)
    r["receipt_sha256"] = hashlib.sha256(json.dumps(
        r, sort_keys=True).encode()).hexdigest()
    return r


def operator(**kw):
    totals = {"live_walk": 15, "demo_evidence": 10,
              "rehearse": 10, "brain_measure": 6}
    stages = [{"stage": n, "verdict": "pass",
               "beats_pass": totals[n], "beats_total": totals[n],
               "demo_blockers": [], "demo_ready": True,
               "judge_progress": "5/5" if n == "rehearse" else None,
               "receipt_sha256": "b" * 64,
               "brain_legs": ["gemini", "groq"]
               if n == "brain_measure" else None,
               "brain_scope": "guest"
               if n == "brain_measure" else None,
               "brain_leg_max_age_s": 5
               if n == "brain_measure" else None}
              for n in totals]
    r = {"schema": "devon-operator/1", "at": AT, "base": BASE,
         "expected_build": HEAD, "health": health(), "wall_ms": 1,
         "run_nonce": "1" * 16, "honest": "SELF-REPORTED LOG",
         "stages": stages, "verdict": "pass",
         "stamp_stable_after_stages": True, "demo_blockers": [],
         "demo_ready": True, "host_class": "pinned_live",
         "local_proven": False, "live_proven": True}
    r.update(kw)
    return seal(r)


def _sub_health():
    keys = ("ok", "mock", "build_sha", "build_exact", "day",
            "operator", "submission", "entry", "connector",
            "model_key", "brain", "brain_live", "connector_fresh",
            "connector_fresh_at", "automation_configured",
            "brain_fallback", "brain_chain", "brain_operator",
            "evidence_bundle", "doors")
    return {k: health()[k] for k in keys}


def submission(**kw):
    checks = [{"check": n, "pass": True, "detail": "ok"}
              for n in (["operator_receipt_valid"] + ['no_unfilled_fill', 'packet_head_exact', 'packet_tests_filled', 'canonical_beats', 'deadline_and_hand_steps', 'post_draft_x', 'post_draft_bluesky', 'post_draft_linkedin', 'post_draft_reddit', 'form_title', 'form_description', 'form_code_live', 'form_post_url', 'form_video_url', 'no_secrets', 'tests_count_sane', 'no_overclaim']
                        + ["health_recheck_stable"])]
    r = {"schema": "devon-submission-rehearsal/1", "at": AT,
         "base": BASE, "expected_build": HEAD,
         "health": _sub_health(), "checks": checks,
         "checks_run": len(checks), "operator_verdict": "pass",
         "demo_blockers": [], "demo_ready": True,
         "verdict": "rehearsal_pass", "rehearsal_ready": True,
         "submit_allowed": False, "post_allowed": False,
         "live": False, "host_class": "pinned_live",
         "local_proven": False, "live_proven": True,
         "wall_ms": 1, "run_nonce": "2" * 16,
         "honest": "SELF-REPORTED LOG"}
    r.update(kw)
    return seal(r)


def entry(**kw):
    names = (["operator_receipt_valid",
              "submission_receipt_valid"] + ['no_unfilled_fill', 'packet_head_exact', 'packet_tests_filled', 'canonical_beats', 'deadline_and_hand_steps', 'post_draft_x', 'post_draft_bluesky', 'post_draft_linkedin', 'post_draft_reddit', 'form_title', 'form_description', 'form_code_live', 'form_post_url', 'form_video_url', 'no_secrets', 'tests_count_sane', 'no_overclaim']
             + ["post_url_strict_platform",
                "attestations_present", "live_honesty_fields",
                "before_deadline", "health_recheck_stable"])
    checks = [{"check": n, "pass": True, "detail": "ok"}
              for n in names]
    deadline = datetime.datetime(
        2027, 1, 2, 7, 59, tzinfo=datetime.timezone.utc)
    r = {"schema": "devon-entry-readiness/1", "at": AT,
         "base": BASE, "expected_build": HEAD,
         "health": _sub_health(), "checks": checks,
         "checks_run": len(checks), "demo_blockers": [],
         "demo_ready": True, "entry_ready": True,
         "attestations_operator_attested": [
             "entrant_confirmed", "billing_confirmed",
             "keep_alive_through_jan7"],
         "missing_attestations": [],
         "deadline": "11:59 PM Pacific, Friday 2027-01-01",
         "seconds_to_deadline": int(
             (deadline - NOW).total_seconds()),
         "offline_checks_only": False, "verdict": "entry_ready",
         "submit_allowed": False, "post_allowed": False,
         "live": False, "host_class": "pinned_live",
         "local_proven": False, "live_proven": True,
         "wall_ms": 1, "run_nonce": "3" * 16,
         "honest": "SELF-REPORTED LOG"}
    r.update(kw)
    return seal(r)


def brain(scope="guest", legs=("gemini", "groq"), **kw):
    leg = {"gemini": {"model": "gemini-2.5-flash",
                      "chain_attempted": ["gemini"],
                      "latency_ms": 100,
                      "usage": {"prompt_tokens": 5,
                                "completion_tokens": 5},
                      "age_s": 5, "seq": 1},
           "groq": {"model": "openai/gpt-oss-120b",
                    "chain_attempted": ["gemini", "groq"],
                    "latency_ms": 100,
                    "usage": {"prompt_tokens": 5,
                              "completion_tokens": 5},
                    "age_s": 5, "seq": 2}}
    both = set(legs) == {"gemini", "groq"}
    names = ["chain_order_gemini_groq", "legs_structure_fresh",
             "live_consistency", "blocker_consistency",
             "state_surface", "stamp_stable_after_checks"]
    r = {"schema": "devon-brain-measure/1", "at": AT, "base": BASE,
         "expected_build": HEAD,
         "health": {k: health()[k] for k in (
             "ok", "mock", "build_sha", "build_exact",
             "build_stamp", "day", "brain_contract",
             "brain_fallback", "brain_chain", "brain_operator",
             "evidence_bundle", "doors", "model_key", "connector")},
         "scope": scope,
         "checks": [{"check": n, "pass": True} for n in names],
         "legs_present": sorted(legs),
         "legs": {k: leg[k] for k in legs},
         "brain_live": bool(legs),
         "demo_blockers": [] if both
         else ["brain_fallback_not_proven"],
         "demo_ready": both,
         "verdict": "pass" if both
         else "blocked_fallback_not_proven",
         "host_class": "pinned_live", "local_proven": False,
         "live_proven": both,
         "run_nonce": ("4" if scope == "guest" else "5") * 16,
         "honest": "self-reported log"}
    r.update(kw)
    return seal(r)


spec = importlib.util.spec_from_file_location(
    "evidence_tool", ROOT / "tools" / "evidence_bundle.py")
eb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(eb)
ATTEST = list(eb.ATTESTATIONS)


def receipts(**over):
    r = {"operator": operator(), "submission": submission(),
         "entry": entry(), "brain_guest": brain("guest"),
         "brain_owner": brain("owner")}
    r.update(over)
    return r


def run(rec=None, **kw):
    kw.setdefault("attestations", ATTEST)
    kw.setdefault("post_url", "https://x.com/example/status/1")
    kw.setdefault("submit_confirmation", "conf-123")
    kw.setdefault("now", NOW)
    kw.setdefault("opener", opener_for(health()))
    return eb.run_bundle(HEAD, rec or receipts(), **kw)


class EvidenceBundle(unittest.TestCase):
    def test_bundle_ready(self):
        out = run()
        self.assertEqual(out["verdict"], "bundle_ready",
                         out["checks"])
        self.assertTrue(out["bundle_ready"])
        self.assertFalse(out["submit_allowed"])
        self.assertFalse(out["post_allowed"])
        self.assertFalse(out["live"])
        self.assertEqual(out["missing_hand_steps"], [])
        self.assertEqual(
            out["hand_steps"]["redeploy_stamp"],
            "verified_live_health_gate")
        self.assertEqual(set(out["receipts"]),
                         {"operator", "submission", "entry",
                          "brain_guest", "brain_owner"})

    def test_blocked_stamp_zero_checks(self):
        out = run(opener=opener_for(health(build_sha="c" * 40)))
        self.assertEqual(out["verdict"], "blocked_build_stamp")
        self.assertEqual(out["checks"], [])
        self.assertIsNone(out["receipts"])
        self.assertIsNone(out["missing_hand_steps"])

    def test_unreachable(self):
        def boom(req, timeout=30):
            raise OSError("down")
        out = run(opener=boom)
        self.assertEqual(out["verdict"], "unreachable")
        self.assertEqual(out["checks"], [])

    def test_missing_hand_steps_named(self):
        out = run(attestations=[], post_url="",
                  submit_confirmation="")
        self.assertEqual(out["verdict"], "blocked_hand_steps")
        for step in ("grants_caps", "automation_cron",
                     "entrant_billing_keep_alive", "post_url",
                     "submit_confirmation"):
            self.assertIn(step, out["missing_hand_steps"])
        self.assertNotIn("redeploy_stamp",
                         out["missing_hand_steps"])
        self.assertFalse(out["bundle_ready"])

    def test_bad_post_url_and_confirmation(self):
        out = run(post_url="https://example.com/post")
        self.assertIn("post_url", out["missing_hand_steps"])
        out = run(submit_confirmation="gsk_" + "x" * 30)
        self.assertIn("submit_confirmation",
                      out["missing_hand_steps"])

    def test_mixed_head_and_host_refused(self):
        out = run(receipts(entry=entry(expected_build="c" * 40)))
        self.assertEqual(out["verdict"], "fail")
        out = run(receipts(brain_owner=brain(
            "owner", base="https://evil.example.com")))
        self.assertEqual(out["verdict"], "fail")

    def test_minted_hash_refused(self):
        e = entry()
        e["verdict"] = "entry_ready"
        e["demo_blockers"] = ["brain_not_live"]  # stale hash
        self.assertEqual(run(receipts(entry=e))["verdict"],
                         "fail")
        b = brain("owner")
        b["legs"] = {}
        self.assertEqual(
            run(receipts(brain_owner=b))["verdict"], "fail")

    def test_brain_one_leg_and_wrong_scope(self):
        out = run(receipts(brain_owner=brain(
            "owner", legs=("gemini",))))
        self.assertEqual(out["verdict"], "fail")
        out = run(receipts(brain_owner=brain("guest")))
        self.assertEqual(out["verdict"], "fail")

    def test_stale_and_unordered_refused(self):
        old = (NOW - datetime.timedelta(hours=2)).strftime(
            "%Y-%m-%dT%H:%M:%SZ")
        self.assertEqual(
            run(receipts(entry=entry(at=old)))["verdict"],
            "fail")
        early = (NOW - datetime.timedelta(minutes=30)).strftime(
            "%Y-%m-%dT%H:%M:%SZ")
        # submission before operator breaks ordering
        out = run(receipts(submission=submission(at=early)))
        self.assertEqual(out["verdict"], "fail")

    def test_duplicate_receipt_refused(self):
        g = brain("guest")
        out = run(receipts(brain_owner=dict(g, scope="owner")))
        self.assertEqual(out["verdict"], "fail")

    def test_brain_leg_age_stacking_refused(self):
        b = brain("owner")
        for leg in b["legs"].values():
            leg["age_s"] = 3500
        seal(b)
        later = NOW + datetime.timedelta(seconds=200)
        # receipt itself still fresh (200s), legs truly 3700s old
        out = run(receipts(brain_owner=b), now=later)
        self.assertEqual(out["verdict"], "fail")

    def test_offline_never_passes(self):
        out = run(offline=True)
        self.assertEqual(out["verdict"],
                         "blocked_health_unverified")
        self.assertFalse(out["live_proven"])
        self.assertEqual(out["hand_steps"]["redeploy_stamp"],
                         "missing")

    def test_health_dressing_refused(self):
        out = run(opener=opener_for(health(
            brain_live=False, automation_configured=False,
            connector="banana", connector_fresh=False)))
        self.assertEqual(out["verdict"], "fail")
        self.assertFalse(out["bundle_ready"])

    def test_deadline_crossed_not_ready(self):
        late = datetime.datetime(2027, 1, 2, 8, 29,
                                 tzinfo=datetime.timezone.utc)
        at = "2027-01-02T07:58:00Z"
        fresh = dict(_sub_health(),
                     connector_fresh_at="2027-01-02 07:58 UTC")
        rec = receipts(
            operator=operator(at=at),
            submission=submission(at=at, health=fresh),
            entry=entry(at=at, seconds_to_deadline=60,
                        health=fresh),
            brain_guest=brain("guest", at=at),
            brain_owner=brain("owner", at=at))
        out = run(rec, now=late, opener=opener_for(health(
            connector_fresh_at="2027-01-02 08:29 UTC")))
        self.assertEqual(out["verdict"], "blocked_deadline")
        self.assertFalse(out["bundle_ready"])

    def test_invented_check_names_refused(self):
        s = submission()
        s["checks"] = [{"check": n, "pass": True, "detail": "ok"}
                       for n in (["operator_receipt_valid"]
                                 + [f"packet_{i}"
                                    for i in range(17)]
                                 + ["health_recheck_stable"])]
        s["checks_run"] = len(s["checks"])
        seal(s)
        self.assertEqual(
            run(receipts(submission=s))["verdict"], "fail")
        e = entry()
        e["checks"] = e["checks"][:-1]
        e["checks_run"] = len(e["checks"])
        seal(e)
        self.assertEqual(run(receipts(entry=e))["verdict"],
                         "fail")

    def test_hand_labels_host_bound(self):
        out = run(base="http://127.0.0.1:8000")
        self.assertEqual(out["verdict"], "blocked_hand_steps")
        self.assertFalse(out["bundle_ready"])
        self.assertIn("redeploy_stamp",
                      out["missing_hand_steps"])
        self.assertIn("automation_cron",
                      out["missing_hand_steps"])
        out = run(offline=True)
        self.assertIn("automation_cron",
                      out["missing_hand_steps"])

    def test_brain_shape_and_nonce_reuse(self):
        b = brain("owner", run_nonce="junk", honest="whatever")
        b["health"] = dict(b["health"], junk="x")
        del b["health"]["brain_contract"]
        seal(b)
        self.assertEqual(
            run(receipts(brain_owner=b))["verdict"], "fail")
        rec = receipts()
        for r in rec.values():
            r["run_nonce"] = "f" * 16
            seal(r)
        self.assertEqual(run(rec)["verdict"], "fail")

    def test_post_url_query_port_and_secret_confirmation(self):
        for url in ("https://x.com/a/status/1?session=abc123",
                    "https://x.com/a/status/1?sig=abc123",
                    "https://x.com:8443/a/status/1"):
            out = run(post_url=url)
            self.assertIn("post_url", out["missing_hand_steps"],
                          url)
            self.assertIsNone(out["post_url"])
        for conf in ("sk_live_" + "x" * 16, "xoxb-" + "1" * 12):
            out = run(submit_confirmation=conf)
            self.assertIn("submit_confirmation",
                          out["missing_hand_steps"], conf)

    def test_surface_and_chat(self):
        s = app._evidence_surface(app._blank(), False)
        self.assertEqual(s["version"], "evidence-bundle-v1")
        self.assertFalse(s["bundle_ready"])
        self.assertFalse(s["submit_allowed"])
        self.assertFalse(s["ran_in_app"])
        self.assertEqual(len(s["hand_steps"]), 6)
        src = (ROOT / "app.py").read_text()
        self.assertIn("evidence bundle|show evidence bundle", src)
        self.assertIn('"demo.evidence"', src)
        self.assertIn('"evidence": _evidence_surface', src)

    def test_health_gate_fields(self):
        src = (ROOT / "app.py").read_text()
        self.assertIn(
            '"day": "today-board-v15-doors-evidence"', src)
        self.assertIn('"evidence_bundle":', src)
        for name in ("live_walk", "demo_evidence", "rehearse",
                     "operator", "submission_rehearsal",
                     "entry_readiness", "brain_measure",
                     "evidence_bundle"):
            text = (ROOT / "tools" / (name + ".py")).read_text()
            self.assertIn("today-board-v15-doors-evidence",
                          text, name)
            if name not in ("submission_rehearsal",):
                self.assertIn("evidence-bundle-v1", text, name)


if __name__ == "__main__":
    unittest.main()
