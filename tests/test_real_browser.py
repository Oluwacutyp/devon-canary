"""Real browser organ: CDP-driven headless Chrome, not fetch snapshot.

Integration leg serves a JS-rendered page + search/POST forms from a
loopback fixture via the internal _allow_local test seam (never exposed
by the HTTP route); production guard refuses private addresses.
"""
import base64, os, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app

PAGE = """<!doctype html><title>Fixture</title>
<h1 id=h>loading</h1>
<form action="/search" method="get"><input name="q" id="q" placeholder="Search">
<button id="go" type="submit">Search</button></form>
<form action="/order" method="post"><input name="item" value="book">
<button id="pay" type="submit">Pay now</button></form>
<input type="password" id="pw" name="pw">
<a id="dl" href="/file.txt" download>Download file</a>
<div style="height:2400px"></div><p id="bottom">bottom-marker</p>
<script>
document.getElementById('h').textContent='JS rendered hello';
document.cookie='fixture_session=abc123; path=/';
</script>"""

class _Fix(BaseHTTPRequestHandler):
    hits = []
    def do_GET(self):
        _Fix.hits.append(self.path)
        if self.path.startswith("/search"):
            body = ("<title>Results</title><h1>Results for query</h1>"
                    "<p id=r>result-row one</p><a href='/'>home</a>")
        elif self.path == "/file.txt":
            body = "downloaded-bytes"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Disposition",
                             "attachment; filename=file.txt")
            self.end_headers(); self.wfile.write(body.encode()); return
        elif self.path == "/captcha":
            body = ("<title>Check</title><p>Verify you are human</p>"
                    "<iframe src='https://www.google.com/recaptcha/api2/anchor'></iframe>")
        else:
            body = PAGE
        raw = body.encode()
        self.send_response(200); self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(raw))); self.end_headers()
        self.wfile.write(raw)
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        _Fix.hits.append("POST " + self.path + " " +
                         self.rfile.read(n).decode())
        raw = b"<title>Ordered</title><h1>Order placed</h1>"
        self.send_response(200); self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(raw))); self.end_headers()
        self.wfile.write(raw)
    def log_message(self, *a): pass

class Guards(unittest.TestCase):
    def test_status_honest_engine_and_capabilities(self):
        st = app.browser_status()
        self.assertIn(st["engine"], ("cdp-chrome", "fetch-fallback"))
        for cap in ("navigate", "click", "type", "tabs", "screenshot",
                    "extract", "download", "wait", "confirm-gate",
                    "captcha-handoff"):
            self.assertIn(cap, st["capabilities"])
        if st["engine"] == "fetch-fallback":
            self.assertIn("no JavaScript", st["honest_limits"])
        if st["chrome"]:
            # Binary present = provision ready, never stale "failed"
            # from an earlier provision attempt (live d68dbba seam).
            self.assertEqual(st["provision"]["state"], "ready")
    def test_ssrf_refusals(self):
        for url in ("http://127.0.0.1/admin", "http://10.0.0.5/",
                    "http://169.254.169.254/latest/meta-data/",
                    "http://[::1]/", "file:///etc/passwd",
                    "https://user:pass@example.com/",
                    "https://example.com:8443/", "gopher://example.com/"):
            with self.assertRaises(ValueError, msg=url):
                app._browser_guard(url)
        self.assertFalse(app._browser_url_allowed("http://192.168.1.1/x"))
        self.assertFalse(app._browser_url_allowed("data:text/html,hi"))
        self.assertTrue(app._browser_url_allowed("about:blank"))
    def test_consequential_classification(self):
        for label in ("Pay now", "Place order", "Checkout", "Sign in",
                      "Log in", "Delete account", "Send message",
                      "Submit application", "Buy"):
            self.assertTrue(app._browser_consequential(label), label)
        for label in ("Search", "Next", "Read more", "Show results"):
            self.assertFalse(app._browser_consequential(label), label)
    def test_captcha_detection(self):
        self.assertTrue(app._browser_captcha(
            "Verify you are human", ["https://www.google.com/recaptcha/x"]))
        self.assertFalse(app._browser_captcha("Welcome home", []))
    def test_ws_frame_roundtrip(self):
        frame = app._ws_frame(b"hello cdp", mask=b"\x01\x02\x03\x04")
        payload, opcode, rest = app._ws_parse(frame)
        self.assertEqual((payload, opcode, rest), (b"hello cdp", 1, b""))
        big = app._ws_frame(b"x" * 70000, mask=b"\x05\x06\x07\x08")
        payload, opcode, rest = app._ws_parse(big)
        self.assertEqual(len(payload), 70000)
    def test_navigate_falls_back_labelled_when_no_chrome(self):
        # Before provision lands (or mock), UI navigate must serve the
        # labelled fetch engine, not error; real-only actions refuse.
        old_engine = os.environ.get("DEVON_BROWSER_ENGINE")
        os.environ["DEVON_BROWSER_ENGINE"] = "fetch"
        orig_fetch, orig_guard = app._browser_fetch, app._browser_guard
        app._browser_guard = lambda u: u
        app._browser_fetch = lambda url, cookies=None, data=None: (
            url, "<title>T</title><h1>fetch hello</h1>", {}, 200)
        try:
            sess = app.personal_state("")["session"]
            out = app.browser_action("navigate", sess,
                                     url="https://example.com/")
            self.assertTrue(out["ok"])
            self.assertEqual(out["engine"], "fetch-fallback")
            self.assertIn("fetch hello", out["page"]["text"])
            self.assertIn("no JavaScript", out["honest_limits"])
            shot = app.browser_action("screenshot", sess)
            # Honest structure snapshot supersedes raise: never a
            # fake pixel screenshot without Chrome.
            self.assertIn("structure snapshot", str(shot))
            self.assertIn("not a pixel", str(shot))
        finally:
            app._browser_fetch, app._browser_guard = orig_fetch, orig_guard
            if old_engine is None:
                os.environ.pop("DEVON_BROWSER_ENGINE", None)
            else:
                os.environ["DEVON_BROWSER_ENGINE"] = old_engine
    def test_proxy_parts_strips_credentials_for_chrome(self):
        server, user, pw = app._browser_proxy_parts(
            "http://alice:s3cret@proxy.example:3128")
        self.assertEqual(server, "http://proxy.example:3128")
        self.assertEqual((user, pw), ("alice", "s3cret"))
        self.assertEqual(app._browser_proxy_parts(""),
                         ("", "", ""))
        self.assertEqual(app._browser_proxy_parts("socks5://h:1080"),
                         ("socks5://h:1080", "", ""))
    def test_ui_live_viewport_surface(self):
        for needle in ("browser-viewport", "browser-tabs", "browser-log",
                       "browser-back", "browser-forward", "browser-shot",
                       "browser-takeover", "browser-confirm",
                       "browser-task", "browser-engine", "browser-bar"):
            self.assertIn(needle, app.HTML)
        # Empty URL/task must say so, never a dead click.
        self.assertIn('toast("Give Devon a URL first")', app.HTML)
        self.assertIn('toast("Give Devon a browser task first")', app.HTML)

@unittest.skipUnless(app._chrome_bin(), "no chrome/chromium binary here")
class LiveChrome(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), _Fix)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.port}"
    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        os.environ["DEVON_BROWSER_HOME"] = os.path.join(self.tmp, "vault")
        os.environ["DEVON_BROWSER_ENGINE"] = "cdp"
        _Fix.hits = []
        self.sess = app.personal_state("")["session"]
    def tearDown(self):
        try: app.browser_action("close", self.sess)
        except Exception: pass
        os.environ.pop("DEVON_BROWSER_ENGINE", None)
    def act(self, action, **kw):
        kw["_allow_local"] = True
        return app.browser_action(action, self.sess, **kw)
    def test_js_render_search_screenshot_tabs_history(self):
        out = self.act("navigate", url=self.base + "/")
        self.assertEqual(out["engine"], "cdp-chrome")
        self.assertIn("JS rendered hello", out["page"]["text"])
        self.assertTrue(out["steps"] and out["receipt"]["hash"])
        shot = self.act("screenshot")
        png = base64.b64decode(shot["screenshot_png_b64"])
        self.assertTrue(png.startswith(b"\x89PNG"), png[:8])
        # type + submit safe GET search form
        self.act("type", selector="#q", text="devon browser")
        out = self.act("click", selector="#go")
        self.assertIn("result-row one", out["page"]["text"])
        self.assertTrue(any(h.startswith("/search?q=devon")
                            for h in _Fix.hits), _Fix.hits)
        out = self.act("back")
        self.assertIn("JS rendered hello", out["page"]["text"])
        out = self.act("forward")
        self.assertIn("result-row one", out["page"]["text"])
        # tabs
        out = self.act("tab_new", url=self.base + "/captcha")
        self.assertEqual(len(out["tabs"]), 2)
        self.assertTrue(out["page"]["captcha"])
        self.assertIn("takeover", out["page"]["captcha_handoff"].lower())
        out = self.act("tab_switch", tab=0)
        self.assertIn("result-row", out["page"]["text"])
        out = self.act("extract", selector="#r")
        self.assertIn("result-row one", out["extract"]["text"])
        out = self.act("wait", text="result-row", timeout_ms=3000)
        self.assertTrue(out["waited"])
    def test_confirm_gate_password_refusal_and_download(self):
        self.act("navigate", url=self.base + "/")
        with self.assertRaises(ValueError):
            self.act("type", selector="#pw", text="hunter2")
        out = self.act("click", selector="#pay")
        self.assertTrue(out["needs_confirm"])
        self.assertFalse(any(h.startswith("POST /order")
                             for h in _Fix.hits), _Fix.hits)
        out = self.act("confirm", token=out["confirm_token"])
        self.assertIn("Order placed", out["page"]["text"])
        self.assertTrue(any(h.startswith("POST /order")
                            for h in _Fix.hits))
        self.act("navigate", url=self.base + "/")
        out = self.act("download", selector="#dl")
        self.assertEqual(out["download"]["filename"], "file.txt")
        self.assertIn("downloaded-bytes",
                      base64.b64decode(out["download"]["data_b64"]).decode())
    def test_plan_and_cookie_vault_persistence(self):
        out = self.act("act", plan=[
            {"action": "navigate", "url": self.base + "/"},
            {"action": "wait", "text": "JS rendered hello"},
            {"action": "type", "selector": "#q", "text": "plan query"},
            {"action": "click", "selector": "#go"},
            {"action": "extract", "selector": "#r"},
            {"action": "screenshot"}])
        self.assertTrue(out["ok"])
        self.assertGreaterEqual(len(out["steps"]), 6)
        self.assertIn("result-row", out["extract"]["text"])
        cookies = self.act("cookies")
        names = [c["name"] for c in cookies["cookies"]]
        self.assertIn("fixture_session", names)
        self.assertNotIn("abc123", str(cookies))  # values never exposed
        # close + reopen: profile vault on disk keeps the session cookie
        self.act("close")
        self.act("navigate", url=self.base + "/")
        names = [c["name"] for c in self.act("cookies")["cookies"]]
        self.assertIn("fixture_session", names)
    def test_scroll(self):
        self.act("navigate", url=self.base + "/")
        out = self.act("scroll", dy=1200)
        self.assertGreaterEqual(out["page"]["scroll_y"], 1000)

if __name__ == "__main__":
    unittest.main()
