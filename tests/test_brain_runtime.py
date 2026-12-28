import os, pathlib, sys, tempfile, threading, time, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME",
                      tempfile.mktemp(suffix="-brain-runtime.json"))
os.environ.setdefault("DEVON_OWNER_KEY", "brain-runtime-owner")
sys.path.insert(0, str(ROOT))
import app  # noqa: E402


def ok(text="probe ok", pt=10, ct=5, rid="req-1"):
    return {"text": text,
            "usage": {"prompt_tokens": pt, "completion_tokens": ct},
            "request_id": rid}


class BrainRuntime(unittest.TestCase):
    def setUp(self):
        self.mock, self.transport = app.MOCK, app._BRAIN_TRANSPORT
        app.MOCK = False
        os.environ["DEVON_BRAIN_FAKE"] = "1"
        for k in ("DEVON_BRAIN", "DEVON_BRAIN_DAILY_CALL_CAP",
                  "DEVON_BRAIN_DAILY_TOKEN_CAP"):
            os.environ.pop(k, None)
        self.calls = []

    def tearDown(self):
        app.MOCK, app._BRAIN_TRANSPORT = self.mock, self.transport
        os.environ.pop("DEVON_BRAIN_FAKE", None)
        for k in ("DEVON_BRAIN", "DEVON_BRAIN_DAILY_CALL_CAP",
                  "DEVON_BRAIN_DAILY_TOKEN_CAP"):
            os.environ.pop(k, None)

    def fake(self, fn):
        def transport(provider, model, messages, timeout_ms,
                      max_tokens):
            self.calls.append((provider, model, messages))
            return fn(provider, model)
        app._BRAIN_TRANSPORT = transport

    def test_gemini_primary_receipt_earns_leg(self):
        self.fake(lambda p, m: ok(rid="gem-1"))
        r = app.chat("brain probe")
        self.assertEqual(r["tool"], "brain.gemini")
        self.assertEqual([c[0] for c in self.calls], ["gemini"])
        self.assertEqual(self.calls[0][1], "gemini-2.5-flash")
        brain = r["state"]["brain"]
        self.assertTrue(brain["live"])
        self.assertEqual(brain["measurement"]["legs_present"],
                         ["gemini"])
        self.assertFalse(brain["measurement"]["fallback_proven"])
        self.assertEqual(brain["runtime"]["spend_today"]["calls"], 1)
        self.assertEqual(brain["runtime"]["spend_today"]["tokens"], 15)
        self.assertEqual(
            brain["runtime"]["spend_today"]["reserved_tokens"], 0)

    def test_gemini_failure_falls_back_to_groq_both_legs(self):
        def fn(p, m):
            if p == "gemini":
                raise app._BrainLegError("gemini_http_503")
            return ok("groq answer", rid="groq-1")
        self.fake(fn)
        sid = app.chat("brain probe")["state"]["session"]
        # first probe above already fell back; do primary in new scope
        self.calls.clear()
        self.fake(lambda p, m: ok(rid="gem-2"))
        sid2 = app.chat("brain probe")["state"]["session"]
        self.calls.clear()
        self.fake(fn)
        r = app.chat("brain probe fallback", session=sid2)
        self.assertEqual(r["tool"], "brain.groq")
        self.assertEqual(r["brain"]["chain_attempted"],
                         ["gemini", "groq"])
        # forced fallback really attempts gemini with probe model
        self.assertEqual(self.calls[0][1],
                         "gemini-0-force-fallback-probe")
        self.assertEqual(self.calls[1][1], "openai/gpt-oss-120b")
        brain = r["state"]["brain"]
        self.assertEqual(brain["measurement"]["legs_present"],
                         ["gemini", "groq"])
        self.assertTrue(brain["measurement"]["fallback_proven"])
        self.assertNotIn("brain_not_live",
                         r["state"]["proof"]["blockers"])
        self.assertNotIn("brain_fallback_not_proven",
                         r["state"]["proof"]["blockers"])
        self.assertTrue(sid)

    def test_both_legs_fail_no_receipt_named(self):
        def fn(p, m):
            raise app._BrainLegError(p + "_unavailable")
        self.fake(fn)
        r = app.chat("ask brain explain tides simply")
        self.assertEqual(r["tool"], "brain.unavailable")
        self.assertIn("gemini_unavailable", r["reply"])
        self.assertIn("groq_unavailable", r["reply"])
        self.assertFalse(r["state"]["brain"]["live"])
        self.assertEqual(
            r["state"]["brain"]["measurement"]["legs_present"], [])

    def test_not_enabled_and_fake_without_gate_never_call(self):
        app._BRAIN_TRANSPORT = lambda *a: ok()
        os.environ.pop("DEVON_BRAIN_FAKE", None)
        r = app.chat("brain probe")
        self.assertEqual(r["tool"], "brain.not_enabled")
        self.assertFalse(r["state"]["brain"]["live"])

    def test_mock_never_calls_or_receipts(self):
        app.MOCK = True
        self.fake(lambda p, m: ok())
        r = app.chat("brain probe")
        self.assertEqual(r["tool"], "brain.mock")
        self.assertEqual(self.calls, [])
        self.assertFalse(r["state"]["brain"]["live"])

    def test_spend_cap_blocks_before_call(self):
        os.environ["DEVON_BRAIN_DAILY_CALL_CAP"] = "1"
        self.fake(lambda p, m: ok(rid="cap-1"))
        r1 = app.chat("brain probe")
        sid = r1["state"]["session"]
        r2 = app.chat("brain probe", session=sid)
        self.assertEqual(r2["tool"], "brain.cap_exceeded")
        self.assertEqual(len(self.calls), 1)  # second never called

    def test_secret_in_refused_secret_out_redacted(self):
        self.fake(lambda p, m: ok("key gsk_" + "A" * 24))
        r = app.chat("ask brain my api_key = batterysecret9")
        self.assertEqual(r["tool"], "brain.refused-secret")
        self.assertEqual(self.calls, [])
        r2 = app.chat("ask brain say hello")
        self.assertIn("redacted", r2["reply"])
        self.assertNotIn("gsk_", r2["reply"])

    def test_usage_missing_fails_leg_no_estimated_receipt(self):
        def fn(p, m):
            if p == "gemini":
                return {"text": "hi", "usage": {}, "request_id": "x"}
            return ok("groq ok", rid="g-usage")
        self.fake(fn)
        r = app.chat("brain probe")
        self.assertEqual(r["tool"], "brain.groq")
        self.assertIn("gemini_usage_or_text_missing",
                      r["brain"]["errors"])

    def test_call_happens_without_home_lock(self):
        seen = {}

        def fn(p, m):
            # Another thread must be able to take the home lock
            # while the provider call is in flight.
            got = []

            def grab():
                acquired = app._home_lock.acquire(timeout=2)
                got.append(acquired)
                if acquired:
                    app._home_lock.release()
            t = threading.Thread(target=grab)
            t.start(); t.join(3)
            seen["lock_free"] = got == [True]
            return ok(rid="lock-1")
        self.fake(fn)
        r = app.chat("brain probe")
        self.assertEqual(r["tool"], "brain.gemini")
        self.assertTrue(seen["lock_free"])

    def test_unscripted_fallback_uses_brain_when_enabled(self):
        self.fake(lambda p, m: ok("tides are lunar", rid="u-1"))
        r = app.chat("explain why the moon pulls the ocean")
        self.assertEqual(r["tool"], "brain.gemini")
        self.assertIn("tides are lunar", r["reply"])

    def test_unscripted_without_brain_stays_deterministic(self):
        app._BRAIN_TRANSPORT = None
        r = app.chat("explain why the moon pulls the ocean")
        self.assertEqual(r["tool"], "fallback")
        self.assertIn("not enabled", r["reply"])

    def test_op_id_retry_replays_never_recalls(self):
        self.fake(lambda p, m: ok(rid="op-1"))
        r1 = app.chat("brain probe", op_id="brain-op-1234")
        sid = r1["state"]["session"]
        r2 = app.chat("brain probe", session=sid,
                      op_id="brain-op-1234")
        self.assertTrue(r2.get("replayed"))
        self.assertEqual(r2["reply"], r1["reply"])
        self.assertEqual(len(self.calls), 1)

    def test_context_is_own_scope_and_rule_guarded(self):
        sid = app.chat("remember that my sister Adaeze loves chess")[
            "state"]["session"]
        app.chat("never comment on posts", session=sid)
        self.fake(lambda p, m: ok(rid="ctx-1"))
        r = app.chat("ask brain what does my sister love",
                     session=sid)
        self.assertEqual(r["tool"], "brain.gemini")
        system = self.calls[0][2][0]["content"]
        self.assertIn("Adaeze", system)
        self.assertIn("never comment", system)
        # other scope context must not contain it
        self.calls.clear()
        app.chat("ask brain hello there friend")
        self.assertNotIn("Adaeze", self.calls[0][2][0]["content"])


if __name__ == "__main__":
    unittest.main()
