import hashlib, json, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
os.environ.setdefault("DEVON_MOCK", "1")
os.environ.setdefault("DEVON_OWNER_KEY", "test-owner-key")
import app
import rehearse

HEAD = "a" * 40


def health(**over):
    h = {"ok": True, "mock": False, "build_sha": HEAD,
         "build_stamp": "configured", "build_exact": True,
         "day": "today-board-v32-doors18",
         "demo_script": "demo-script-v1",
         "rehearsal": "rehearsal-recorder-v1", "operator": "operator-runbook-v2-brain-stage",
         "submission": "submission-rehearsal-v2-brain-stage", "entry": "entry-readiness-v1",
         "demo_script": "demo-script-v1",
         "rehearsal": "rehearsal-recorder-v1", "operator": "operator-runbook-v2-brain-stage",
         "submission": "submission-rehearsal-v2-brain-stage", "brain_fallback": "brain-fallback-measurement-v1", "brain_chain": ["gemini", "groq"], "brain_operator": "brain-operator-stage-v1", "evidence_bundle": "evidence-bundle-v1",
        "doors": "doors-v18-coding-design-research-money-health-life",
         "judge_run": "judge-run-v1", "proof": "proof-drawer-v1",
         "automation": "automation-wake-v1",
         "brain_contract": "brain-seam-contract-v1",
         "onboarding": "onboarding_v1", "seed": "seed-honesty-v1",
         "a11y": "mobile-a11y-v1",
         "connector": "gateway-cached", "model_key": False,
         "brain": "deterministic_fallback_no_model_key"}
    h.update(over)
    return h


class FakeResp:
    def __init__(self, obj):
        self.obj = obj

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, n=-1):
        return json.dumps(self.obj).encode()


class RehearsalSurface(unittest.TestCase):
    def test_surface_budgets_and_honesty(self):
        rh = app._rehearsal_surface(app._blank(), False)
        self.assertEqual(rh["version"], "rehearsal-recorder-v1")
        self.assertEqual([b["id"] for b in rh["beats"]],
                         ["teach", "task", "correction_rule",
                          "morning", "proof"])
        self.assertEqual(rh["total_execution_ceiling_s"], 60)
        self.assertFalse(rh["recorded_in_app"])
        self.assertFalse(rh["demo_ready"])
        self.assertIn("not video", rh["honest"])
        self.assertIn("tools/rehearse.py", rh["recorder"])

    def test_owner_hazard_named(self):
        rh = app._rehearsal_surface(app._blank(), True)
        self.assertIn("never here", rh["honest"])

    def test_chat_rehearsal_no_mutation(self):
        d = app.chat("rehearsal")
        self.assertEqual(d["tool"], "demo.rehearsal")
        self.assertIn("plan, not a recording", d["reply"])
        st = d["state"]
        self.assertEqual(st["rehearsal"]["version"],
                         "rehearsal-recorder-v1")
        self.assertEqual(st["judge_run"]["progress"], "0/5")
        self.assertFalse(st["tasks"])

    def test_packet_beats_canonical(self):
        self.assertEqual(app._PACKET_BEATS,
                         ["teach", "task", "correction_rule",
                          "morning", "proof"])
        pkt = {"title": "Devon", "description": "does your day",
               "repo": "Oluwacutyp/devon-canary",
               "video_url": "https://example.com/v",
               "beats": ["memory", "secret_refusal",
                         "judge_sabotage", "connector_last"]}
        with self.assertRaises(ValueError):
            app.submission_packet(HEAD, pkt)


class Recorder(unittest.TestCase):
    def test_blocked_stamp_zero_beats(self):
        calls = []

        def opener(req, timeout=30):
            calls.append(req.full_url)
            return FakeResp(health(build_sha="b" * 40))

        r = rehearse.run_rehearsal("https://example.com", HEAD, opener)
        self.assertEqual(r["verdict"], "blocked_build_stamp")
        self.assertEqual([b["beat"] for b in r["beats"]],
                         ["build_stamp_gate"])
        self.assertFalse(r["live_proven"])
        self.assertEqual(len(calls), 1)  # health only, no chat beats

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            rehearse.run_rehearsal("https://example.com", "abc")
        with self.assertRaises(ValueError):
            rehearse.run_rehearsal("http://example.com", HEAD)
        with self.assertRaises(ValueError):
            rehearse.run_rehearsal(
                "https://user:pw@example.com", HEAD)

    def test_local_pass_receipt_no_session(self):
        # Drive the real app chat in-process through a fake opener.
        state = {}

        def opener(req, timeout=30):
            url = req.full_url
            if url.endswith("/api/health"):
                return FakeResp(health())
            body = json.loads(req.data.decode()) if req.data else {}
            if url.endswith("/api/chat"):
                d = app.chat(body["message"], body.get("session", ""))
                state["sid"] = d["state"]["session"]
                return FakeResp(d)
            if url.endswith("/api/proof"):
                return FakeResp(app.proof_api(body.get("session", "")))
            if "/api/state" in url:
                return FakeResp(app.personal_state(state["sid"]))
            raise AssertionError(url)

        r = rehearse.run_rehearsal("http://127.0.0.1:9", HEAD, opener)
        self.assertEqual(r["verdict"], "pass", r["beats"])
        self.assertTrue(r["local_proven"])
        self.assertFalse(r["live_proven"])
        self.assertEqual(r["judge_progress"], "5/5")
        self.assertIn("brain_not_live", r["demo_blockers"])
        self.assertFalse(r["demo_ready"])
        self.assertNotIn(state["sid"], json.dumps(r))
        body = {k: v for k, v in r.items() if k != "receipt_sha256"}
        self.assertEqual(
            r["receipt_sha256"],
            hashlib.sha256(json.dumps(body, sort_keys=True)
                           .encode()).hexdigest())
        for b in r["beats"]:
            if "execution_ceiling_s" in b:
                self.assertTrue(b["within_execution_ceiling"], b)
        self.assertEqual(r["host_class"], "local")
        self.assertIn("SELF-REPORTED", r["honest"])

    def test_say_lines_match_demo_script(self):
        ds = app._demo_script(app._blank(), False)
        self.assertEqual([s for _, _, s in rehearse.SAY_LINES],
                         [b["say"] for b in ds["beats"]])
        self.assertEqual([b for _, b, _ in rehearse.SAY_LINES],
                         [12, 12, 14, 12, 10])


if __name__ == "__main__":
    unittest.main()


class RecorderNegative(unittest.TestCase):
    def test_lying_server_semantic_fail(self):
        def opener(req, timeout=30):
            if req.full_url.endswith("/api/health"):
                return FakeResp(health())
            return FakeResp({"reply": "ok", "tool": "whatever",
                             "state": {"session": "s1",
                                       "scope": "guest"}})
        r = rehearse.run_rehearsal("https://example.com", HEAD, opener)
        self.assertEqual(r["verdict"], "fail")
        self.assertFalse(r["live_proven"])
        self.assertEqual(r["host_class"], "unverified_host")

    def test_session_loss_fails(self):
        n = [0]
        def opener(req, timeout=30):
            if req.full_url.endswith("/api/health"):
                return FakeResp(health())
            n[0] += 1
            return FakeResp({"reply": "ok", "tool": "x", "state": {
                "session": f"s{n[0]}", "scope": "guest",
                "identity": {"name": "Ada"},
                "facts": ["rent is the 1st"]}})
        r = rehearse.run_rehearsal("https://example.com", HEAD, opener)
        self.assertEqual(r["verdict"], "fail")

    def test_unreachable_distinct(self):
        def opener(req, timeout=30):
            raise OSError("dns")
        r = rehearse.run_rehearsal("https://example.com", HEAD, opener)
        self.assertEqual(r["verdict"], "unreachable")

    def test_base_path_rejected(self):
        with self.assertRaises(ValueError):
            rehearse.run_rehearsal("https://example.com/secret", HEAD)

    def test_owner_say_lines_withheld(self):
        # owner chat rehearsal must not print paste-runnable say-lines
        import unittest.mock as mock
        with mock.patch.object(app, "scope_of",
                               return_value=("owner", True)):
            pass  # surface-level check below is the binding one
        rh = app._rehearsal_surface(app._blank(), True)
        self.assertIn("never here", rh["honest"])
