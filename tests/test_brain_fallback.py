import hashlib, importlib.util, json, os, pathlib, sys, tempfile
import time, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME",
                      tempfile.mktemp(suffix="-brain.json"))
os.environ.setdefault("DEVON_OWNER_KEY", "brain-owner-key")
sys.path.insert(0, str(ROOT))
import app  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "brain_measure", ROOT / "tools" / "brain_measure.py")
bm = importlib.util.module_from_spec(spec); spec.loader.exec_module(bm)

HASH = hashlib.sha256(b"req").hexdigest()


def record(me, prov="gemini", **kw):
    args = dict(provider=prov,
                model="gemini-2.5-flash" if prov == "gemini"
                else "openai/gpt-oss-120b",
                chain_attempted=["gemini"] if prov == "gemini"
                else ["gemini", "groq"],
                latency_ms=120,
                usage={"prompt_tokens": 10, "completion_tokens": 5},
                request_id_hash=hashlib.sha256(prov.encode()).hexdigest(), cap_enforced=True,
                timeout_ms=10000)
    args.update(kw)
    return app.record_brain_provider_receipt(me, **args)


class BrainFallback(unittest.TestCase):
    def setUp(self):
        self.mock = app.MOCK
        app.MOCK = False
        self.me = app._sanitize_me(app._blank(), "guest:brain-test")

    def tearDown(self):
        app.MOCK = self.mock

    def test_chain_order_and_no_earn_without_receipt(self):
        bs = app._brain_surface(self.me)
        self.assertEqual([c["provider"] for c in bs["chain"]],
                         ["gemini", "groq"])
        self.assertFalse(bs["live"])
        self.assertIn("brain_not_live",
                      app._proof_drawer(self.me)["blockers"])

    def test_fresh_signed_receipts_earn_both_legs(self):
        record(self.me, "gemini")
        bs = app._brain_surface(self.me)
        self.assertTrue(bs["live"])
        self.assertFalse(bs["measurement"]["fallback_proven"])
        record(self.me, "groq")
        bs = app._brain_surface(self.me)
        self.assertEqual(bs["measurement"]["legs_present"],
                         ["gemini", "groq"])
        self.assertTrue(bs["measurement"]["fallback_proven"])
        self.assertNotIn("brain_not_live",
                         app._proof_drawer(self.me)["blockers"])

    def test_forged_stale_cross_scope_mock_earn_nothing(self):
        record(self.me, "gemini")
        forged = json.loads(json.dumps(self.me))
        forged["receipts"][-1]["brain"]["latency_ms"] = 1
        self.assertFalse(app._brain_surface(forged)["live"])
        other = app._sanitize_me(app._blank(), "guest:other")
        other["receipts"] = self.me["receipts"]
        self.assertFalse(app._brain_surface(other)["live"])
        stale = app._sanitize_me(app._blank(), "guest:brain-test")
        with self.assertRaises(ValueError):
            record(stale, "gemini",
                   fresh_at=int(time.time()) - 7200)
        app.MOCK = True
        with self.assertRaises(ValueError):
            record(self.me, "groq")

    def test_invalid_receipts_refused(self):
        for kw in ({"chain_attempted": ["groq"]},
                   {"model": "gpt-4o"},
                   {"cap_enforced": False},
                   {"latency_ms": 99999},
                   {"usage": {"prompt_tokens": -1,
                              "completion_tokens": 0}},
                   {"request_id_hash": "nope"},
                   {"fresh_at": int(time.time()) + 600}):
            with self.assertRaises(ValueError, msg=str(kw)):
                record(self.me, "gemini", **kw)
        self.assertEqual(self.me["receipts"], [])

    def test_groq_gemini_secret_shapes_redacted(self):
        for text in ("gsk_" + "A" * 24, "AIza" + "B" * 24,
                     "remember groq key gsk_" + "C" * 24):
            self.assertTrue(app._secret_shaped(text), text[:12])
            self.assertEqual(app._safe_text(text), "[redacted]")

    def test_chat_brain_status_exact_no_hijack(self):
        r = app.chat("brain status", session="brainchat1")
        self.assertEqual(r["tool"], "demo.brain")
        self.assertIn("Gemini primary, Groq fallback", r["reply"])
        self.assertIn("live=False", r["reply"])
        r2 = app.chat("brain status of my rent task",
                      session="brainchat1")
        self.assertNotEqual(r2["tool"], "demo.brain")

    def test_measure_gate_and_leg_validation(self):
        health = {"ok": True, "mock": False, "build_sha": "a" * 40,
                  "build_exact": True, "build_stamp": "configured",
                  "day": bm.DAY,
                  "brain_contract": "brain-seam-contract-v1",
                  "brain_fallback": "brain-fallback-measurement-v1",
         "entry": "entry-readiness-v1",
                  "brain_chain": ["gemini", "groq"],
                  "submission": "submission-rehearsal-v2-brain-stage",
                  "operator": "operator-runbook-v2-brain-stage",
                  "brain_chain": ["gemini", "groq"], "brain_operator": "brain-operator-stage-v1", "evidence_bundle": "evidence-bundle-v1",
        "doors": "doors-v28-coding-design-research-money-health-life",
                  "automation": "automation-wake-v1",
                  "onboarding": "onboarding_v1",
                  "judge_run": "judge-run-v1", "seed": "seed-honesty-v1",
                  "demo_script": "demo-script-v1",
                  "a11y": "mobile-a11y-v1",
                  "rehearsal": "rehearsal-recorder-v1",
                  "proof": "proof-drawer-v1"}
        self.assertTrue(bm._gate_ok(health, "a" * 40))
        health["brain_chain"] = ["groq", "gemini"]
        self.assertFalse(bm._gate_ok(health, "a" * 40))
        leg = {"model": "openai/gpt-oss-120b",
               "chain_attempted": ["gemini", "groq"],
               "latency_ms": 10, "age_s": 5, "seq": 2,
               "usage": {"prompt_tokens": 1, "completion_tokens": 1}}
        self.assertTrue(bm._leg_ok("groq", leg))
        leg["chain_attempted"] = ["groq"]
        self.assertFalse(bm._leg_ok("groq", leg))

    def test_chain_laundering_earns_nothing(self):
        record(self.me, "gemini"); record(self.me, "groq")
        import copy
        for mutate in (
                lambda m: m.update(receipts=list(
                    reversed(m["receipts"])) * 3, receipt_seq=0),
                lambda m: app._authorize_prune(m, [1, 2])):
            m2 = copy.deepcopy(self.me); mutate(m2)
            self.assertFalse(app._brain_surface(m2)["live"])
        with self.assertRaises(ValueError):
            app.record_brain_provider_receipt(
                app._blank(), "gemini", "gemini-2.5-flash",
                ["gemini"], 10, {"prompt_tokens": 1,
                                 "completion_tokens": 1},
                HASH, True, 1000)

    def test_measure_secret_shaped_never_echoed(self):
        import copy
        health = {"ok": True, "mock": False, "build_sha": "a" * 40,
                  "build_exact": True, "build_stamp": "configured",
                  "day": bm.DAY,
                  "brain_contract": "brain-seam-contract-v1",
                  "entry": "entry-readiness-v1",
                  "brain_fallback":
                      "brain-fallback-measurement-v1",
                  "brain_chain": ["gemini", "groq"],
                  "brain_operator": "brain-operator-stage-v1",
                  "doors": "doors-v28-coding-design-research-money-health-life",
                  "submission":
                      "submission-rehearsal-v2-brain-stage",
                  "operator": "operator-runbook-v2-brain-stage",
                  "automation": "automation-wake-v1",
                  "onboarding": "onboarding_v1",
                  "judge_run": "judge-run-v1",
                  "seed": "seed-honesty-v1",
                  "demo_script": "demo-script-v1",
                  "a11y": "mobile-a11y-v1",
                  "rehearsal": "rehearsal-recorder-v1",
                  "proof": "proof-drawer-v1",
                  "evidence_bundle": "evidence-bundle-v1"}
        leg = {"model": "gemini-2.5-flash",
               "chain_attempted": ["gemini"], "latency_ms": 10,
               "age_s": 5, "seq": 1,
               "usage": {"prompt_tokens": 1,
                         "completion_tokens": 1}}
        state = {"mock": False, "scope": "guest",
                 "proof": {"version": "proof-drawer-v1",
                           "blockers":
                               ["brain_fallback_not_proven"]},
                 "brain": {"live": True,
                           "chain": [
                               {"provider": "gemini",
                                "connector": "gemini"},
                               {"provider": "groq",
                                "connector": "groq"}],
                           "contract": {"version":
                                        "brain-seam-contract-v1"},
                           "measurement": {
                               "version":
                                   "brain-fallback-measurement-v1",
                               "legs": {"gemini": leg},
                               "legs_present": ["gemini"],
                               "fallback_proven": False}}}

        class Resp:
            def __init__(self, obj, url):
                self.obj, self.url = obj, url
            def __enter__(self):
                return self
            def __exit__(self, *args):
                pass
            def read(self, _n):
                return json.dumps(self.obj).encode()
            def geturl(self):
                return self.url

        def opener(h, s):
            def call(req, timeout=30):
                obj = h if "/api/health" in req.full_url else s
                return Resp(copy.deepcopy(obj), req.full_url)
            return call

        # One fresh Gemini leg: live, fallback unproven, never
        # live_proven on a local host.
        r = bm.measure("http://127.0.0.1:8765", "a" * 40,
                       opener=opener(health, state))
        self.assertEqual(r["verdict"],
                         "blocked_fallback_not_proven")
        self.assertFalse(r["live_proven"])
        # Secret-shaped base/expected/health never echo.
        secret = "gsk_" + "A" * 24
        bad_health = dict(health, build_sha="AIza" + "B" * 24)
        for base, expected, h in (
                ("http://127.0.0.1:8765/?api_key=" + secret,
                 "a" * 40, health),
                ("http://user:hunter2@127.0.0.1:8765",
                 "a" * 40, health),
                ("http://127.0.0.1:8765", secret, health),
                ("http://127.0.0.1:8765", "a" * 40, bad_health)):
            r = bm.measure(base, expected, opener=opener(h, state))
            blob = json.dumps(r)
            self.assertNotIn(secret, blob)
            self.assertNotIn("AIza", blob)
            self.assertNotIn("hunter2", blob)
            self.assertFalse(r["live_proven"])

    def test_measure_blocked_stamp_zero_checks(self):
        # Unreachable local port: distinct verdict, no legs claimed.
        r = bm.measure("http://127.0.0.1:9", "a" * 40, timeout=2)
        self.assertIn(r["verdict"], ("unreachable",
                                     "blocked_build_stamp"))
        self.assertEqual(r["checks"], [])
        self.assertFalse(r["live_proven"])


if __name__ == "__main__":
    unittest.main()
