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
        "doors": "doors-v1-research-money-health-life",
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

    def test_measure_blocked_stamp_zero_checks(self):
        # Unreachable local port: distinct verdict, no legs claimed.
        r = bm.measure("http://127.0.0.1:9", "a" * 40, timeout=2)
        self.assertIn(r["verdict"], ("unreachable",
                                     "blocked_build_stamp"))
        self.assertEqual(r["checks"], [])
        self.assertFalse(r["live_proven"])


if __name__ == "__main__":
    unittest.main()
