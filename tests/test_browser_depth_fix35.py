"""fix35 browser depth: confirm-token verification, binary download,
type field choice, button click, meta refresh, cookie deletion,
meta charset, upload filename/multipart, blank-tab state, GET form
query replacement. Fetch engine offline via fakes."""
import base64, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app

HOME = """<title>Shop</title><h1>Shop</h1>
<form action="/search?old=1" method="get">
<label for="n1">Note</label><input id="n1" name="note">
<label for="n2">Note again</label><input id="n2" name="note2">
</form>
<form action="/order" method="post">
<input type="hidden" name="tok" value="t1">
<input id="doc" type="file" name="doc">
<button>Pay now</button></form>
<a href="/file.bin">Download file</a>"""
REFRESH = ('<title>Wait</title><meta http-equiv="refresh" '
           'content="0; url=/new"><p>redirecting</p>')
NEW = "<title>New</title><h1>New page</h1>"


class Depth(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        os.environ["DEVON_BROWSER_ENGINE"] = "fetch"
        self.orig = (app._browser_fetch, app._browser_guard,
                     getattr(app, "_browser_fetch_raw", None))
        app._browser_guard = lambda u: u
        self.posts, self.gets = [], []

        def fake_fetch(url, cookies=None, data=None):
            if data:
                self.posts.append((url, data))
                return url, "<title>Done</title><h1>Done</h1>", {}, 200
            self.gets.append(url)
            if url.endswith("/old"):
                return url, REFRESH, {}, 200
            if url.endswith("/new"):
                return url, NEW, {}, 200
            return url, HOME, {}, 200
        app._browser_fetch = fake_fetch
        app._browser_fetch_raw = lambda url, cookies=None: (
            url, b"\x00\xff\xfeBIN\x80", {}, 200)
        self.sess = app.personal_state("")["session"]
        app.browser_action("navigate", self.sess,
                           url="https://shop.example/")

    def tearDown(self):
        app._browser_fetch, app._browser_guard = self.orig[:2]
        if self.orig[2] is None:
            if hasattr(app, "_browser_fetch_raw"):
                del app._browser_fetch_raw
        else:
            app._browser_fetch_raw = self.orig[2]
        os.environ.pop("DEVON_BROWSER_ENGINE", None)

    def test_confirm_token_verified(self):
        out = app.browser_action("submit", self.sess, form=1, fields={})
        self.assertTrue(out["needs_confirm"])
        with self.assertRaises(ValueError):
            app.browser_action("confirm", self.sess, token="wrong")
        self.assertEqual(self.posts, [])
        out = app.browser_action("confirm", self.sess,
                                 token=out["confirm_token"])
        self.assertEqual(len(self.posts), 1)

    def test_download_binary_exact(self):
        out = app.browser_action("download", self.sess,
                                 text="Download file")
        self.assertEqual(base64.b64decode(out["download"]["data_b64"]),
                         b"\x00\xff\xfeBIN\x80")
        self.assertEqual(out["download"]["filename"], "file.bin")

    def test_type_first_match_and_unknown_refused(self):
        out = app.browser_action("type", self.sess, text="Note",
                                 value="hello", submit=False)
        fields = {x["name"]: x.get("value")
                  for f in out["page"]["forms"] for x in f["fields"]}
        self.assertEqual(fields.get("note"), "hello")
        self.assertNotEqual(fields.get("note2"), "hello")
        with self.assertRaises(ValueError):
            app.browser_action("type", self.sess, text="NopeField",
                               value="x", submit=False)

    def test_click_submit_button_gates(self):
        out = app.browser_action("click", self.sess, text="Pay now")
        self.assertTrue(out["needs_confirm"])

    def test_meta_refresh_followed(self):
        out = app.browser_action("navigate", self.sess,
                                 url="https://shop.example/old")
        self.assertTrue(out["page"]["url"].endswith("/new"))
        self.assertIn("New page", out["page"]["headings"])

    def test_blank_tab_not_previous_page(self):
        app.browser_action("tab_new", self.sess)
        app.browser_action("tab_switch", self.sess, tab=0)
        out = app.browser_action("tab_switch", self.sess, tab=1)
        self.assertEqual(out["page"]["url"], "about:blank")

    def test_get_form_replaces_query(self):
        app.browser_action("submit", self.sess, form=0,
                           fields={"note": "x"})
        self.assertTrue(any(u.endswith("/search?note=x")
                            for u in self.gets), self.gets)
        self.assertFalse(any("old=1" in u for u in self.gets))

    def test_upload_filename_sanitized_and_fields_included(self):
        out = app.browser_action(
            "upload", self.sess, text="doc",
            fields={"filename": 'a"\r\nX-Evil: 1.pdf',
                    "content_b64": base64.b64encode(b"PDF!").decode()})
        self.assertTrue(out["needs_confirm"])
        app.browser_action("confirm", self.sess,
                           token=out["confirm_token"])
        body = self.posts[-1][1]
        self.assertNotIn(b"X-Evil", body)
        self.assertIn(b'name="tok"', body)
        self.assertIn(b"PDF!", body)


class FetchWire(unittest.TestCase):
    def _run_fetch(self, raw, headers, cookies=None):
        import email.message
        hdrs = email.message.Message()
        for k, v in headers:
            hdrs[k] = v

        class Resp:
            status = 200
            headers = hdrs

            def read(self, n=-1):
                return raw[:n] if n and n > 0 else raw

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        class Opener:
            def open(self, req, timeout=0):
                return Resp()
        orig = (app.urllib.request.build_opener, app._browser_guard)
        app.urllib.request.build_opener = lambda *a, **k: Opener()
        app._browser_guard = lambda u: u
        try:
            return app._browser_fetch("https://x.example/",
                                      cookies or {})
        finally:
            app.urllib.request.build_opener, app._browser_guard = orig

    def test_cookie_deletion_honored(self):
        _u, _raw, jar, _s = self._run_fetch(
            b"<title>x</title>",
            [("Content-Type", "text/html"),
             ("Set-Cookie", "sid=; Max-Age=0; Path=/")],
            cookies={"sid": "old", "keep": "1"})
        self.assertNotIn("sid", jar)
        self.assertEqual(jar.get("keep"), "1")

    def test_meta_charset_decoded(self):
        raw = ('<meta charset="iso-8859-1"><title>caf\xe9</title>'
               .encode("iso-8859-1"))
        _u, text, _jar, _s = self._run_fetch(
            raw, [("Content-Type", "text/html")])
        self.assertIn("café", text)


if __name__ == "__main__":
    unittest.main()
