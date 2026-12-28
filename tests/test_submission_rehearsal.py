import datetime, hashlib, importlib.util, json, pathlib, sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import app  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "submission_tool", ROOT / "tools" / "submission_rehearsal.py")
sr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sr)

HEAD = "a" * 40
BASE = "https://devon-canary-camdj.sprites.app"
PACKET = (ROOT / "docs/SUBMISSION-PACKET.md").read_text()
REHEARSAL = (ROOT / "docs/SUBMISSION-REHEARSAL.md").read_text()


def health(**kw):
    h = {"ok": True, "mock": False, "build_sha": HEAD,
         "build_exact": True, "build_stamp": "configured",
         "day": "today-board-v32-doors18",
         "operator": "operator-runbook-v2-brain-stage",
         "submission": "submission-rehearsal-v2-brain-stage", "entry": "entry-readiness-v1",
         "submission": "submission-rehearsal-v2-brain-stage", "brain_fallback": "brain-fallback-measurement-v1", "brain_chain": ["gemini", "groq"],
         "submission": "submission-rehearsal-v2-brain-stage", "brain_fallback": "brain-fallback-measurement-v1", "brain_chain": ["gemini", "groq"], "brain_operator": "brain-operator-stage-v1", "evidence_bundle": "evidence-bundle-v1",
        "doors": "doors-v18-coding-design-research-money-health-life",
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


def operator(blockers=None, verdict="pass", base=BASE, at=None):
    blockers = blockers or []
    stages = []
    totals = {"live_walk": 15, "demo_evidence": 10, "rehearse": 10, "brain_measure": 6}
    for name in ("live_walk", "demo_evidence", "rehearse", "brain_measure"):
        stages.append({
            "stage": name, "verdict": verdict,
            "beats_pass": totals[name] if verdict == "pass" else 0,
            "beats_total": totals[name],
            "demo_blockers": list(blockers),
            "demo_ready": verdict == "pass" and not blockers,
            "judge_progress": "5/5" if name == "rehearse" else None,
            "receipt_sha256": "b" * 64,
            "brain_legs": ["gemini", "groq"]
            if name == "brain_measure" else None,
            "brain_scope": "guest"
            if name == "brain_measure" else None,
            "brain_leg_max_age_s": 5
            if name == "brain_measure" else None})
    local = "127.0.0.1" in base
    r = {"schema": "devon-operator/1",
         "at": at or datetime.datetime.now(
             datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "base": base, "expected_build": HEAD,
         "health": health(),
         "wall_ms": 1, "run_nonce": "0" * 16,
         "honest": "SELF-REPORTED LOG",
         "stages": stages, "verdict": verdict,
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
    packet = packet.replace("<FILL:test-count-at-packaged-head>",
                            "200")
    rehearsal = rehearsal.replace(
        "<FILL:exact-landed-main-full-40>", HEAD)
    rehearsal = rehearsal.replace(
        "<FILL:post-url-after-posting-tagging-flydotio>",
        "https://x.com/example/status/1")
    rehearsal = rehearsal.replace("<FILL:video-url-or-none>",
                                  "none")
    return packet, rehearsal


def run(op=None, packet=None, rehearsal=None, **kw):
    p, r = filled()
    return sr.run_rehearsal(
        HEAD, op if op is not None else operator(),
        packet if packet is not None else p,
        rehearsal if rehearsal is not None else r,
        opener=opener_for(health()), **kw)


class SubmissionRehearsal(unittest.TestCase):
    def test_blocked_stamp_zero_checks(self):
        p, r = filled()
        out = sr.run_rehearsal(
            HEAD, operator(), p, r,
            opener=opener_for(health(build_sha="c" * 40)))
        self.assertEqual(out["verdict"], "blocked_build_stamp")
        self.assertEqual(out["checks"], [])
        self.assertEqual(out["checks_run"], 0)
        self.assertFalse(out["rehearsal_ready"])
        self.assertFalse(out["submit_allowed"])
        self.assertFalse(out["post_allowed"])

    def test_unreachable_zero_checks(self):
        def boom(req, timeout=30):
            raise OSError("down")
        p, r = filled()
        out = sr.run_rehearsal(HEAD, operator(), p, r, opener=boom)
        self.assertEqual(out["verdict"], "unreachable")
        self.assertEqual(out["checks"], [])

    def test_pass_ready(self):
        out = run()
        self.assertEqual(out["verdict"], "rehearsal_pass", out)
        self.assertTrue(out["rehearsal_ready"])
        self.assertTrue(out["live_proven"])
        self.assertFalse(out["submit_allowed"])
        self.assertNotIn("session", json.dumps(out))

    def test_pass_with_blockers_blocked_demo_ready(self):
        out = run(op=operator(blockers=["brain_not_live"]))
        self.assertEqual(out["verdict"], "blocked_demo_ready")
        self.assertFalse(out["rehearsal_ready"])
        self.assertEqual(out["demo_blockers"], ["brain_not_live"])

    def test_offline_can_never_pass(self):
        out = run(offline=True)
        self.assertEqual(out["verdict"],
                         "blocked_health_unverified")
        self.assertGreater(out["checks_run"], 0)
        self.assertFalse(out["live_proven"])

    def test_unfilled_fill_fails(self):
        out = run(packet=PACKET, rehearsal=REHEARSAL)
        self.assertEqual(out["verdict"], "fail")
        names = {c["check"]: c["pass"] for c in out["checks"]}
        self.assertFalse(names["no_unfilled_fill"])

    def test_stale_head_fails(self):
        p, r = filled()
        out = run(packet=p + "\nold " + "d" * 40)
        self.assertEqual(out["verdict"], "fail")

    def test_lying_operator_hash_fails(self):
        op = operator()
        op["demo_ready"] = True
        op["demo_blockers"] = ["brain_not_live"]
        out = run(op=op)
        self.assertEqual(out["verdict"], "fail")
        first = out["checks"][0]
        self.assertEqual(first["check"], "operator_receipt_valid")
        self.assertFalse(first["pass"])

    def test_stale_operator_fails(self):
        old = (datetime.datetime.now(datetime.timezone.utc)
               - datetime.timedelta(days=2)).strftime(
                   "%Y-%m-%dT%H:%M:%SZ")
        out = run(op=operator(at=old))
        self.assertEqual(out["verdict"], "fail")
        self.assertIn("operator_receipt_stale",
                      out["checks"][0]["detail"])

    def test_secret_and_overclaim_fail(self):
        p, r = filled()
        out = run(rehearsal=r + "\ntoken=abc123456789 brain is live")
        self.assertEqual(out["verdict"], "fail")
        names = {c["check"]: c["pass"] for c in out["checks"]}
        self.assertFalse(names["no_secrets"])
        self.assertNotIn("abc123456789", json.dumps(out))

    def test_post_draft_missing_tag_fails(self):
        p, r = filled()
        out = run(rehearsal=r.replace("Hack-mas @flydotio. Messy", "Hack-mas. Messy", 1))
        self.assertEqual(out["verdict"], "fail")

    def test_bad_inputs_and_checklist(self):
        with self.assertRaises(ValueError):
            sr.run_rehearsal("abc", operator(), "", "")
        with self.assertRaises(ValueError):
            sr.run_rehearsal(HEAD, operator(), "", "",
                             base="http://example.com")
        self.assertEqual(sr.main(["--checklist"]), 0)
        text = "\n".join(sr.CHECKLIST)
        self.assertIn("never", text)
        self.assertIn("@flydotio", text)

    def test_host_binding_laundering_blocked(self):
        # Local operator receipt + pinned health: never live pass.
        out = run(op=operator(base="http://127.0.0.1:8765"))
        self.assertNotEqual(out["verdict"], "rehearsal_pass")
        self.assertFalse(out["live_proven"])
        # Unverified rehearsal host: blocked_host, not ready.
        p, r = filled()
        out = sr.run_rehearsal(
            HEAD, operator(), p, r, base="https://example.com",
            opener=opener_for(health()))
        self.assertEqual(out["verdict"], "blocked_host")
        self.assertFalse(out["rehearsal_ready"])
        # Pinned host with port: not exact binding.
        out = sr.run_rehearsal(
            HEAD, operator(), p, r,
            base=BASE + ":8443", opener=opener_for(health()))
        self.assertNotEqual(out["verdict"], "rehearsal_pass")

    def test_gate_subset_blocked_zero_checks(self):
        h = health()
        del h["proof"]
        p, r = filled()
        out = sr.run_rehearsal(HEAD, operator(), p, r,
                               opener=opener_for(h))
        self.assertEqual(out["verdict"], "blocked_build_stamp")
        self.assertEqual(out["checks"], [])
        self.assertIsNone(out["demo_blockers"])

    def test_operator_extra_keys_and_brain_blocker(self):
        op = operator()
        op["submit_allowed"] = True
        op["receipt_sha256"] = hashlib.sha256(json.dumps(
            {k: v for k, v in op.items()
             if k != "receipt_sha256"},
            sort_keys=True).encode()).hexdigest()
        self.assertEqual(run(op=op)["verdict"], "fail")
        # Env model_key earns nothing either way: brain both
        # legs via brain_measure stage is the gate, so no env
        # key + both legs still passes.
        p, r = filled()
        out = sr.run_rehearsal(
            HEAD, operator(), p, r,
            opener=opener_for(health(model_key=False)))
        self.assertEqual(out["verdict"], "rehearsal_pass")

    def test_packet_bypasses_fail(self):
        p, r = filled()
        for bad in (r.replace("https://x.com/example/status/1",
                              "https://127.0.0.1/post?auth=abc"),
                    r.replace("<!-- form:video_url -->\nnone",
                              "<!-- form:video_url -->\nnoneXYZ"),
                    r + "\nBearer abcdefgh12345678 GPT-powered "
                        "submission complete",
                    r + "\n<!-- form:post_url -->\n"
                        "https://x.com/a/status/2\n"
                        "<!-- /form:post_url -->"):
            self.assertEqual(run(rehearsal=bad)["verdict"], "fail")

    def test_chat_hijack_regressions(self):
        for msg in ("submission: add task ship rent",
                    "post draft: remember rent is the 3rd"):
            d = app.chat(msg)
            self.assertNotEqual(d["tool"], "demo.submission")

    def test_surface_and_chat_no_mutation(self):
        s = app._submission_surface(app._blank(), False)
        self.assertEqual(s["version"], "submission-rehearsal-v2-brain-stage")
        self.assertFalse(s["ran_in_app"])
        self.assertFalse(s["submit_allowed"])
        self.assertFalse(s["post_allowed"])
        self.assertIn("tools/submission_rehearsal.py", s["dry_run"])
        d = app.chat("submission rehearsal")
        self.assertEqual(d["tool"], "demo.submission")
        self.assertEqual(
            d["state"]["submission"]["version"],
            "submission-rehearsal-v2-brain-stage")
        self.assertIn("brain_not_live",
                      d["state"]["submission"]["blockers"])
        self.assertFalse(d["state"]["submission"]["rehearsal_ready"])


if __name__ == "__main__":
    unittest.main()
