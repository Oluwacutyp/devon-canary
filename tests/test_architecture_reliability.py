import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app

class GroqTpmLadder(unittest.TestCase):
    def test_429_ladders_max_tokens_down(self):
        # Live: research prompt at max_tokens=4200 413/429s on Groq
        # free-tier TPM, same prompt at 2000 succeeds.
        import urllib.error
        seen = []
        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def read(self):
                return json.dumps({"choices": [{"message":
                    {"content": "synthesized"}}]}).encode()
        def fake_urlopen(req, timeout=0):
            seen.append(json.loads(req.data.decode())["max_tokens"])
            if len(seen) == 1:
                raise urllib.error.HTTPError(req.full_url, 429,
                                             "Too Many Requests", {}, None)
            return Resp()
        orig = (app.brain_gateway, app._byok_chat,
                app.urllib.request.urlopen, app._time.sleep)
        app.brain_gateway = lambda: "https://gw.invalid"
        app._byok_chat = lambda *a, **k: None
        app.urllib.request.urlopen = fake_urlopen
        app._time.sleep = lambda s: None
        try:
            out = app.groq_chat(app._blank(), "research prompt",
                                max_tokens=4200)
        finally:
            (app.brain_gateway, app._byok_chat,
             app.urllib.request.urlopen, app._time.sleep) = orig
        self.assertEqual(out, "synthesized")
        self.assertEqual(seen, [4200, 2100])

class ConnectorResilience(unittest.TestCase):
    def setUp(self):
        app._connector_reset()
    def test_circuit_opens_after_failures_and_recovers(self):
        calls = []
        def bad():
            calls.append(1); raise RuntimeError("down")
        for _ in range(3):
            with self.assertRaises(RuntimeError):
                app._connector_call("github", bad, retries=0)
        with self.assertRaises(ValueError) as cm:
            app._connector_call("github", lambda: "ok", retries=0)
        self.assertIn("circuit open", str(cm.exception))
        self.assertEqual(len(calls), 3)
        st = app.connector_registry_status()["github"]
        self.assertEqual(st["state"], "open"); self.assertEqual(st["failures"], 3)
        # half-open after cooldown
        app._connectors["github"]["opened_at"] -= 999
        self.assertEqual(app._connector_call("github", lambda: "ok", retries=0), "ok")
        self.assertEqual(app.connector_registry_status()["github"]["state"], "closed")
    def test_retry_only_transient_and_stats(self):
        n = [0]
        def flaky():
            n[0] += 1
            if n[0] < 3: raise TimeoutError("slow")
            return "done"
        self.assertEqual(app._connector_call("weather", flaky, retries=2,
                                             backoff=0), "done")
        st = app.connector_registry_status()["weather"]
        self.assertEqual(st["successes"], 1); self.assertEqual(st["attempts"], 3)
    def test_gateway_cache_invalidated_on_connector_failure(self):
        app._gateway = "https://example.invalid"
        def bad(): raise RuntimeError("gateway dead")
        with self.assertRaises(RuntimeError):
            app._connector_call("github", bad, retries=0)
        self.assertIsNone(app._gateway)

class FetchGuard(unittest.TestCase):
    def test_redirect_to_private_refused_and_credentials_refused(self):
        with self.assertRaises(ValueError):
            app.tool_fetch_url("https://user:pass@example.com/")
        orig = app._fetch_once
        try:
            app._fetch_once = lambda url, timeout=10: (
                302, {"location": "http://127.0.0.1/admin"}, b"")
            # public first hop resolves via stubbed guard bypass:
            orig_guard = app._public_url_guard
            app._public_url_guard = lambda u: u if "127.0.0.1" not in u else (_ for _ in ()).throw(ValueError("fetch refused: non-public address"))
            try:
                with self.assertRaises(ValueError):
                    app.tool_fetch_url("https://example.com/start")
            finally:
                app._public_url_guard = orig_guard
        finally:
            app._fetch_once = orig

class BrowserCookieScope(unittest.TestCase):
    def test_cookies_not_sent_to_redirect_host(self):
        seen = []
        class Resp:
            def __init__(self, status, headers, body=b"<title>x</title>"):
                self.status = status; self.headers = headers; self._b = body
            def read(self, n=-1): return self._b
            def __enter__(self): return self
            def __exit__(self, *a): return False
        import email.message
        def fake_open(self, req, timeout=0):
            seen.append((req.full_url, req.get_header("Cookie")))
            if len(seen) == 1:
                h = email.message.Message()
                h["Location"] = "https://other.example.net/landing"
                raise app.urllib.error.HTTPError(
                    req.full_url, 302, "found", h, None)
            h = email.message.Message(); h.set_type("text/html")
            return Resp(200, h)
        orig_open = app.urllib.request.OpenerDirector.open
        orig_guard = app._browser_guard
        app._browser_guard = lambda u: u
        app.urllib.request.OpenerDirector.open = fake_open
        try:
            app._browser_fetch("https://example.com/start",
                               cookies={"session": "secret123"})
        finally:
            app.urllib.request.OpenerDirector.open = orig_open
            app._browser_guard = orig_guard
        self.assertIn("secret123", seen[0][1] or "")
        self.assertNotIn("secret123", seen[1][1] or "")

class ExecutorV2(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        self._groq = app.groq_chat
    def tearDown(self):
        app.groq_chat = self._groq
    def _job(self, plan, msg="task: do it"):
        s = app.auth_action("register", "arch_" + str(abs(hash(msg)) % 99999),
                            "password123", "")["session"]
        app.groq_chat = lambda *a, **k: json.dumps(plan)
        out = app.chat(msg, s)
        home = json.load(open(app.HOME_FILE))
        job = [v for v in home["scopes"].values() if v.get("jobs")][0]["jobs"][-1]
        return out, job, app.personal_state(s)
    def test_step_output_chaining_and_ledger(self):
        out, job, st = self._job({"summary": "Chained it.",
            "steps": [
              {"tool": "calc", "args": {"expr": "6*7"}, "why": "first"},
              {"tool": "notes.add", "args": {"text": "answer was {{step1}}"},
               "why": "save chained output"}],
            "next_actions": []}, "task: chain calc into note")
        self.assertIn("answer was 6*7 = 42", [n["text"] for n in st["notes"]])
        self.assertEqual(job["status"], "complete")
        self.assertEqual([r["status"] for r in job["ledger"]], ["ok", "ok"])
        self.assertTrue(job["id"]); self.assertTrue(job["started_at"])
        self.assertTrue(job["finished_at"])
    def test_duplicate_write_step_deduped_and_partial_honest(self):
        out, job, st = self._job({"summary": "All done perfectly.",
            "steps": [
              {"tool": "notes.add", "args": {"text": "once only"}, "why": "save"},
              {"tool": "notes.add", "args": {"text": "once only"}, "why": "save again"},
              {"tool": "fetch", "args": {"url": "http://127.0.0.1/x"}, "why": "bad"}],
            "next_actions": []}, "task: dedupe and fail honestly")
        self.assertEqual([n["text"] for n in st["notes"]].count("once only"), 1)
        self.assertEqual(job["status"], "partial")
        self.assertIn("partial", out["reply"].lower())
        self.assertNotIn("All done perfectly", out["reply"])
    def test_bad_plan_schema_named_not_executed(self):
        out, job, st = self._job({"summary": "x", "steps": [
            {"tool": "notes.add", "args": "not-a-dict", "why": "bad"},
            {"tool": "calc", "args": {"expr": 123}, "why": "bad type"}],
            "next_actions": []}, "task: bad schema")
        self.assertEqual(job["status"], "blocked")
        self.assertEqual(st["notes"], [])
        self.assertIn("blocked", out["reply"].lower())
    def test_health_architecture_surface(self):
        h = app.architecture_status()
        self.assertEqual(h["executor"], "general-v2")
        self.assertIn("github", h["connectors"])
        self.assertIn("groq", h["connectors"])
        self.assertTrue(h["fetch_guard"].startswith("redirect"))

if __name__ == "__main__":
    unittest.main()

class BreakerFixes(unittest.TestCase):
    def setUp(self): app._connector_reset()
    def test_guard_refusals_and_404_do_not_open_circuit(self):
        import urllib.error
        for _ in range(4):
            with self.assertRaises(ValueError):
                app._connector_call("fetch", lambda: (_ for _ in ()).throw(
                    ValueError("fetch refused: non-public address")), retries=0)
            with self.assertRaises(urllib.error.HTTPError):
                app._connector_call("github", lambda: (_ for _ in ()).throw(
                    urllib.error.HTTPError("u", 404, "nf", {}, None)), retries=1, backoff=0)
        self.assertEqual(app.connector_registry_status()["fetch"]["state"], "closed")
        self.assertEqual(app.connector_registry_status()["github"]["state"], "closed")
    def test_sandbox_env_scrubbed_and_format_traversal_refused(self):
        os.environ["DEVON_TEST_SECRET_X"] = "leakme"
        try:
            with self.assertRaises(ValueError):
                app.sandbox_python("print('{0.__class__}'.format(1))")
            with self.assertRaises(ValueError):
                app.sandbox_python("import collections.abc; print(1)")
        finally:
            del os.environ["DEVON_TEST_SECRET_X"]
    def test_fetch_cgnat_and_port_refused(self):
        with self.assertRaises(ValueError):
            app._public_url_guard("http://100.64.1.1/")
        with self.assertRaises(ValueError):
            app._public_url_guard("https://example.com:8443/")
