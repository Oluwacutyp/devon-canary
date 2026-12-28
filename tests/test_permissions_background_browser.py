import base64, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app

def b64u_dec(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))

class Push(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        app._push_sent.clear()
    def test_vapid_keypair_and_jwt_verifies(self):
        pub = app.vapid_public_key()
        raw = b64u_dec(pub)
        self.assertEqual(len(raw), 65); self.assertEqual(raw[0], 4)
        jwt = app._vapid_jwt("https://fcm.googleapis.com/fcm/send/abc")
        head, claims, sig = jwt.split(".")
        self.assertEqual(json.loads(b64u_dec(claims))["aud"],
                         "https://fcm.googleapis.com")
        self.assertTrue(app._p256_verify(raw, (head + "." + claims).encode(),
                                         b64u_dec(sig)))
        # persisted: same key next call (subscriptions stay valid)
        self.assertEqual(app.vapid_public_key(), pub)
    def test_subscribe_validate_pending_ack(self):
        st = app.personal_state("")
        sess = st["session"]
        with self.assertRaises(ValueError):
            app.push_action("subscribe", sess, subscription={
                "endpoint": "http://127.0.0.1/x", "keys": {}})
        out = app.push_action("subscribe", sess, subscription={
            "endpoint": "https://fcm.googleapis.com/fcm/send/xyz",
            "keys": {"p256dh": "BPk", "auth": "secret"}})
        self.assertEqual(out["subscriptions"], 1)
        app.push_action("test", sess)
        pend = app.push_action("pending", sess)
        self.assertEqual(len(pend["notifications"]), 1)
        self.assertIn("test", pend["notifications"][0]["title"].lower())
        app.push_action("ack", sess, ids=[pend["notifications"][0]["id"]])
        self.assertEqual(app.push_action("pending", sess)["notifications"], [])
        # tickle was attempted to the endpoint (mock records, no network)
        self.assertTrue(app._push_sent)
        self.assertEqual(app.push_action("unsubscribe", sess,
            endpoint="https://fcm.googleapis.com/fcm/send/xyz")["subscriptions"], 0)

class Background(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        app._push_sent.clear()
    def test_due_reminder_fires_once_and_notifies(self):
        sess = app.personal_state("")["session"]
        app.chat("remind me to drink water today 00:01", sess)
        fired = app.background_tick()
        self.assertGreaterEqual(fired, 1)
        pend = app.push_action("pending", sess)["notifications"]
        self.assertTrue(any("drink water" in n["body"] for n in pend))
        self.assertEqual(app.background_tick(), 0)  # once, not every minute
    def test_watch_change_notifies(self):
        sess = app.personal_state("")["session"]
        orig_g = app._browser_guard; app._browser_guard = lambda u: u
        try:
            app.watch_action("add", sess, url="https://example.com/",
                             label="Example")
        finally:
            app._browser_guard = orig_g
        pages = iter(["<html><title>A</title>hello</html>",
                      "<html><title>A</title>hello</html>",
                      "<html><title>A</title>CHANGED</html>"])
        orig = app._browser_fetch
        app._browser_fetch = lambda url, cookies=None, data=None: (
            url, next(pages), {}, 200)
        try:
            app.background_tick(force_watches=True)   # baseline
            app.background_tick(force_watches=True)   # same: quiet
            self.assertEqual(app.push_action("pending", sess)["notifications"], [])
            app.background_tick(force_watches=True)   # changed: notify
        finally:
            app._browser_fetch = orig
        pend = app.push_action("pending", sess)["notifications"]
        self.assertTrue(any("Example" in n["title"] for n in pend))

class Browser(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
    def test_parse_links_forms_snapshot(self):
        page = app._parse_page("https://example.com/a",
            "<html><head><title>Hi &amp; bye</title></head><body>"
            "<h1>Head</h1><p>Some text here.</p>"
            "<a href='/next'>Next page</a>"
            "<form action='/search' method='get'>"
            "<input name='q'><input type='submit' value='Go'></form>"
            "</body></html>")
        self.assertEqual(page["title"], "Hi & bye")
        self.assertEqual(page["links"][0]["url"], "https://example.com/next")
        self.assertEqual(page["forms"][0]["fields"][0]["name"], "q")
        svg = app._snapshot_svg(page)
        self.assertIn("<svg", svg); self.assertIn("Hi", svg)
    def test_ssrf_and_password_form_refused(self):
        with self.assertRaises(ValueError):
            app._browser_guard("http://127.0.0.1/admin")
        with self.assertRaises(ValueError):
            app._browser_guard("file:///etc/passwd")
        sess = app.personal_state("")["session"]
        orig = app._browser_fetch
        app._browser_fetch = lambda url, cookies=None, data=None: (
            url, "<form action='/login' method='post'>"
                 "<input name='u'><input type='password' name='p'></form>",
            {}, 200)
        orig_g = app._browser_guard; app._browser_guard = lambda u: u
        try:
            page = app.browser_action("open", sess, url="https://example.com/")
            with self.assertRaises(ValueError):
                app.browser_action("submit", sess, form=0,
                                   fields={"u": "x", "p": "y"})
        finally:
            app._browser_fetch = orig; app._browser_guard = orig_g
        self.assertTrue(page["page"]["forms"][0]["has_password"])
    def test_browser_history_and_tool_registered(self):
        sess = app.personal_state("")["session"]
        orig = app._browser_fetch
        app._browser_fetch = lambda url, cookies=None, data=None: (
            url, "<title>T</title><p>body text</p>", {}, 200)
        orig_g = app._browser_guard; app._browser_guard = lambda u: u
        try:
            out = app.browser_action("open", sess, url="https://example.com/")
        finally:
            app._browser_fetch = orig; app._browser_guard = orig_g
        self.assertEqual(out["page"]["title"], "T")
        hist = app.browser_action("history", sess)
        self.assertEqual(len(hist["history"]), 1)
        reg = app._tool_registry(app._blank(), False)
        self.assertIn("browser", reg)

class Surface(unittest.TestCase):
    def test_sw_manifest_permissions_ui(self):
        sw = app.SW_JS
        for needle in ("push", "notificationclick", "sync", "periodicsync",
                       "devon-outbox", "showNotification"):
            self.assertIn(needle, sw)
        man = app.manifest()
        self.assertEqual(man["display"], "standalone")
        self.assertTrue(man["shortcuts"])
        for needle in ("perm-notify", "perm-install", "perm-mic", "perm-geo",
                       "perm-bg", "page-browser", "browser-url",
                       "pushManager.subscribe", "periodicSync",
                       "sync.register", "storage.persist"):
            self.assertIn(needle, app.HTML)
        health = app.background_status()
        self.assertIn("honest_limits", health)

if __name__ == "__main__":
    unittest.main()
