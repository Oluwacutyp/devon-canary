"""Final2 residuals (live 6421ddf): CDP snapshot/audit returned {},
wait_for missed input values, research synthesis died when the big
Groq model's daily token pool (TPD) was exhausted."""
import io, json, os, sys, tempfile, threading, unittest
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app

HTML = ("<html lang='en'><head><title>Preset</title>"
        "<meta name='viewport' content='width=device-width'></head>"
        "<body><h1>Preset page</h1>"
        "<form action='/search'><input name='q' value='preset-token-42'>"
        "<button>Search</button></form>"
        "<img src='/x.png'><a href='/next'>Next page</a></body></html>")

def _http429(body):
    return urllib.error.HTTPError(
        "https://gw.invalid", 429, "Too Many Requests", {},
        io.BytesIO(json.dumps({"error": {"message": body}}).encode()))

class FetchDevtools(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        self._env = os.environ.get("DEVON_BROWSER_ENGINE")
        os.environ["DEVON_BROWSER_ENGINE"] = "fetch"
        self._fetch, self._guard = app._browser_fetch, app._browser_guard
        app._browser_guard = lambda u: u
        app._browser_fetch = lambda url, cookies=None, data=None: (
            url, HTML, {}, 200)
        self.sess = app.personal_state("")["session"]
    def tearDown(self):
        app._browser_fetch, app._browser_guard = self._fetch, self._guard
        if self._env is None:
            os.environ.pop("DEVON_BROWSER_ENGINE", None)
        else:
            os.environ["DEVON_BROWSER_ENGINE"] = self._env
    def test_snapshot_audit_real_and_wait_for_input_value(self):
        out = app.browser_action("open", self.sess,
                                 url="https://example.com/")
        self.assertTrue(out["page"]["snapshot"]["elements"])
        snap = app.browser_action("snapshot", self.sess)["snapshot"]
        self.assertTrue(snap["elements"], snap)
        self.assertIn("preset-token-42", json.dumps(snap))
        audit = app.browser_action("audit", self.sess)["audit"]
        self.assertIn("score", audit)
        self.assertTrue(any("alt" in i["issue"] for i in audit["issues"]),
                        audit)
        wait = app.browser_action("wait_for", self.sess,
                                  text="preset-token-42")
        self.assertTrue(wait["found"], wait)
    def test_legacy_cdp_last_without_devtools_keys_rebuilds(self):
        # Live shape: CDP _persist_browser stored last with no
        # snapshot/audit keys -> actions returned {}.
        app.browser_action("open", self.sess, url="https://example.com/")
        home = app.load_home()
        me = next(iter(home["scopes"].values()))
        last = me["browser"]["last"]
        for k in ("snapshot", "audit", "console", "network",
                  "performance"):
            last.pop(k, None)
        app.save_home(home)
        snap = app.browser_action("snapshot", self.sess)["snapshot"]
        self.assertTrue(snap.get("elements"), snap)
        audit = app.browser_action("audit", self.sess)["audit"]
        self.assertIn("score", audit, audit)

class _Fix(BaseHTTPRequestHandler):
    def do_GET(self):
        raw = ("<!doctype html><html lang='en'><title>LiveFix</title>"
               "<meta name='viewport' content='width=device-width'>"
               "<h1>Live fixture</h1><img src='/x.png'>"
               "<form action='/search'><input name='q' id='q'>"
               "<button id='go'>Search</button></form>"
               "<script>console.log('fixture-console-line')</script>"
               ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers(); self.wfile.write(raw)
    def log_message(self, *a): pass

@unittest.skipUnless(app._chrome_bin(), "no chrome/chromium binary here")
class CdpDevtools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), _Fix)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        os.environ["DEVON_BROWSER_HOME"] = os.path.join(self.tmp, "vault")
        os.environ["DEVON_BROWSER_ENGINE"] = "cdp"
        self.sess = app.personal_state("")["session"]
    def tearDown(self):
        try: app.browser_action("close", self.sess)
        except Exception: pass
        os.environ.pop("DEVON_BROWSER_ENGINE", None)
    def act(self, action, **kw):
        kw["_allow_local"] = True
        return app.browser_action(action, self.sess, **kw)
    def test_cdp_snapshot_audit_wait_for_typed_value(self):
        out = self.act("navigate", url=f"http://127.0.0.1:{self.port}/")
        page = out["page"]
        self.assertTrue(page["snapshot"]["elements"], page.keys())
        self.assertIn("score", page["audit"])
        snap = self.act("snapshot")["snapshot"]
        self.assertTrue(snap["elements"], snap)
        fields = [e for e in snap["elements"] if e.get("field") == "q"]
        self.assertTrue(fields and fields[0].get("uid"), snap)
        audit = self.act("audit")["audit"]
        self.assertIn("score", audit, audit)
        self.assertTrue(any("alt" in i["issue"]
                            for i in audit["issues"]), audit)
        console = self.act("console")["console"]
        self.assertIn("fixture-console-line", json.dumps(console))
        network = self.act("network")["network"]
        self.assertTrue(network, network)
        self.act("type", selector="#q", text="typed-value-99")
        wait = self.act("wait_for", text="typed-value-99")
        self.assertTrue(wait["found"], wait)
        snap2 = self.act("snapshot")["snapshot"]
        self.assertIn("typed-value-99", json.dumps(snap2))

class BrainLadder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        self._gw = app.brain_gateway
        app.brain_gateway = lambda: "https://gw.invalid"
        self._post = getattr(app, "_groq_post", None)
        self._http = app._byok_http
        self._cool = getattr(app, "_MODEL_COOLDOWN", None)
        if isinstance(self._cool, dict):
            self._cool.clear()
        self._gem = os.environ.pop("GEMINI_API_KEY", None)
        self._goog = os.environ.pop("GOOGLE_API_KEY", None)
        self.calls = []
    def tearDown(self):
        app.brain_gateway = self._gw
        if self._post is not None:
            app._groq_post = self._post
        app._byok_http = self._http
        if isinstance(self._cool, dict):
            self._cool.clear()
        for k, v in (("GEMINI_API_KEY", self._gem),
                     ("GOOGLE_API_KEY", self._goog)):
            if v is not None:
                os.environ[k] = v
    def _me(self):
        return {"identity": {}, "facts": [], "tasks": [], "chat": []}
    def test_tpd_exhausted_ladders_to_smaller_groq_model(self):
        def post(gw, payload):
            self.calls.append(dict(payload))
            if payload["model"] == app.BRAIN_MODEL:
                raise _http429(
                    "Rate limit reached for model "
                    f"{app.BRAIN_MODEL} on tokens per day (TPD): "
                    "Limit 200000, Used 200000. Please try again in 1h")
            return {"choices": [{"message": {"content": "small hi"}}],
                    "usage": {"total_tokens": 42}}
        app._groq_post = post
        reply = app.groq_chat(self._me(), "research synthesis please",
                              max_tokens=2400)
        self.assertEqual(reply, "small hi")
        models = [c["model"] for c in self.calls]
        self.assertEqual(models[0], app.BRAIN_MODEL)
        self.assertIn("qwen/qwen3.8-27b", models)
        small = self.calls[models.index("qwen/qwen3.8-27b")]
        self.assertLessEqual(small["max_tokens"], 2400)
        # TPD-exhausted model is cooled down: next call skips it.
        self.calls.clear()
        app.groq_chat(self._me(), "again", max_tokens=800)
        self.assertNotIn(app.BRAIN_MODEL,
                         [c["model"] for c in self.calls])
    def test_qwen_rung_low_effort_and_token_fit(self):
        def post(gw, payload):
            self.calls.append(dict(payload))
            if not payload["model"].startswith("qwen"):
                raise _http429("tokens per day (TPD) exhausted")
            return {"choices": [{"message": {"content": "qwen hi"}}],
                    "usage": {}}
        app._groq_post = post
        reply = app.groq_chat(self._me(), "x" * 40000, max_tokens=2400)
        self.assertEqual(reply, "qwen hi")
        qwen = [c for c in self.calls
                if c["model"].startswith("qwen")][0]
        self.assertEqual(qwen.get("reasoning_effort"), "low")
        # token fit: prompt estimate + max_tokens stays in TPM window
        self.assertLessEqual(qwen["max_tokens"], 1600)
    def test_gemini_env_key_after_groq_ladder_exhausted(self):
        os.environ["GEMINI_API_KEY"] = "AIza-test-key"
        def post(gw, payload):
            self.calls.append(payload["model"])
            raise _http429("tokens per day (TPD) exhausted")
        app._groq_post = post
        seen = {}
        def http(url, headers, payload):
            seen.update(url=url, headers=headers, payload=payload)
            return 200, {"choices": [{"message": {"content": "gem hi"}}],
                         "usage": {}}
        app._byok_http = http
        reply = app.groq_chat(self._me(), "synthesize", max_tokens=2400)
        self.assertEqual(reply, "gem hi")
        self.assertIn("generativelanguage.googleapis.com", seen["url"])
        self.assertIn("gemini", seen["payload"]["model"])
        self.assertNotIn("AIza-test-key", json.dumps(self.calls))
        os.environ.pop("GEMINI_API_KEY", None)
    def test_all_exhausted_raises_named_ladder(self):
        def post(gw, payload):
            raise _http429("tokens per day (TPD) exhausted")
        app._groq_post = post
        with self.assertRaises(RuntimeError) as ctx:
            app.groq_chat(self._me(), "synthesize", max_tokens=2400)
        msg = str(ctx.exception)
        self.assertIn("exhausted", msg.lower())
        self.assertIn("gpt-oss-20b", msg)
    def test_byok_groq_key_ladders_smaller_model_on_429(self):
        s = app.auth_action("register", "ladder_user",
                            "password123", "")["session"]
        app.byok_action("add", s, provider="groq",
                        api_key="gsk-" + "x" * 24)
        home = app.load_home()
        me = next(iter(home["scopes"].values()))
        def http(url, headers, payload):
            self.calls.append(dict(payload))
            if payload["model"] == "openai/gpt-oss-120b":
                return 429, {"error": {"message":
                                        "tokens per day (TPD) used up"}}
            return 200, {"choices": [{"message": {"content": "byok small"}}],
                         "usage": {"prompt_tokens": 5,
                                   "completion_tokens": 3}}
        app._byok_http = http
        reply = app.groq_chat(me, "synthesize", max_tokens=2400)
        self.assertEqual(reply, "byok small")
        self.assertIn("qwen/qwen3.8-27b",
                      [c["model"] for c in self.calls])

    def test_all_rungs_tpm_waits_out_window_then_answers(self):
        import unittest.mock as mock
        state = {"n": 0}
        def post(gw, payload):
            state["n"] += 1
            if state["n"] <= 6:  # 3 rungs x shrink retry TPM (fix5 shrink) in same minute
                raise _http429(
                    "Rate limit reached on tokens per minute (TPM). "
                    "Please try again in 30s")
            return {"choices": [{"message": {"content": "after wait"}}],
                    "usage": {}}
        app._groq_post = post
        with mock.patch.object(app._time, "sleep") as slept:
            reply = app.groq_chat(self._me(), "synthesize",
                                  max_tokens=2400)
        self.assertEqual(reply, "after wait")
        self.assertTrue(any(c.args and c.args[0] >= 30
                            for c in slept.call_args_list),
                        slept.call_args_list)
    def test_rate_limit_429_never_opens_connector_circuit(self):
        app._connector_reset()
        for _ in range(4):
            with self.assertRaises(urllib.error.HTTPError):
                app._connector_call(
                    "groq",
                    lambda: (_ for _ in ()).throw(
                        _http429("tokens per day (TPD) exhausted")),
                    retries=0)
        row = app.connector_registry_status()["groq"]
        self.assertEqual(row["state"], "closed", row)

class ResearchRepair(unittest.TestCase):
    def test_rejected_draft_repaired_not_rewritten(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "rs_fixture", os.path.join(os.path.dirname(
                os.path.abspath(__file__)), "test_research_synthesis.py"))
        fx = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fx)
        good = fx.GOOD_REPORT
        bad = good.replace(
            "No source here gives per-city grosses, setlist changes, "
            "or confirmed support acts for every date [S1][S3].",
            "No source here gives per-city grosses, setlist changes, "
            "or confirmed support acts for every date.")
        self.assertNotEqual(bad, good)
        calls = []
        orig = app.groq_chat
        def fake(me, msg, max_tokens=800):
            calls.append(msg)
            return bad if len(calls) == 1 else good
        app.groq_chat = fake
        try:
            report, ok, reasons = app._research_synthesize(
                {}, "Killers touring", list(fx.SOURCES))
        finally:
            app.groq_chat = orig
        self.assertTrue(ok, reasons)
        self.assertIn("REPAIR THIS DRAFT", calls[1])
        self.assertIn("uncited section: gaps", calls[1])

if __name__ == "__main__":
    unittest.main()
