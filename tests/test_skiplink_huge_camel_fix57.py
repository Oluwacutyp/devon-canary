import os, sys, time, unittest
os.environ.setdefault("DEVON_MOCK", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import avatar, motion

def distinct(n, size=1890):
    return ["lorem ipsum dolor sit amet " * 70 + " " * i
            for i in range(n)]

class Fix57(unittest.TestCase):
    def test_skip_links_first_in_body(self):
        src = open(os.path.join(ROOT, "app.py")).read()
        shell = src[src.find("_HTML_SHELL"):]
        body = shell.find("<body")
        skiplink = shell.find('class="skiplink" href="#main"', body)
        skipchat = shell.find('class="skip" href="#chat"', body)
        sidebar = shell.find('id="sidebar"', body)
        self.assertTrue(body < skiplink < sidebar, (body, skiplink, sidebar))
        self.assertTrue(body < skipchat < sidebar, (body, skipchat, sidebar))
        self.assertIn(".skip:focus{left:8px;top:56px}", shell)
        mir = open(os.path.join(ROOT, "docs", "index.html")).read()
        mb = mir.find("<body")
        self.assertTrue(mb < mir.find('class="skiplink"', mb)
                        < mir.find('id="sidebar"', mb))

    def test_huge_benign_allowed_fast(self):
        t = time.time()
        r = avatar.avatar_action("status", {"note": distinct(500)})
        self.assertIsInstance(r, dict)
        self.assertLess(time.time() - t, 15)
        t = time.time()
        r = avatar.avatar_action("audience", {"messages": [
            {"user": "u%d" % i, "text": "hello stream " * 20}
            for i in range(200)]})
        self.assertIn("queue", r)
        self.assertLess(time.time() - t, 15)

    def test_huge_secret_refused_fast(self):
        cases = [
            {"note": distinct(499) + ["password is FakeSecret99!"]},
            {"text": "hello world " * 7000 + " password is FakeSecret99!"},
            {"note": distinct(200), "password": "FakeSecret99!"},
            {"note": distinct(200), "a": "password", "b": "FakeSecret99!"},
            {"note": distinct(200) + ["sk-" + "A" * 24]},
        ]
        for payload in cases:
            t = time.time()
            with self.assertRaises(ValueError, msg=str(list(payload))):
                avatar.avatar_action("status", payload)
            self.assertLess(time.time() - t, 15)

    def test_small_payload_unchanged(self):
        r = avatar.avatar_action("status", {"username": "alice"})
        self.assertIsInstance(r, dict)
        with self.assertRaises(ValueError):
            avatar.avatar_action("status", {"password": "FakeSecret99!"})

    def test_js_camel_parity(self):
        js = motion.MOTION_JS
        self.assertTrue("VERBS57" in js)
        self.assertTrue("u=camel57(u);" in js)
        self.assertTrue(r"(\S*[a-z][A-Z]\S*)" in js)
        # Python direction: camel indirect value redacted, plain kept
        self.assertNotIn("FakeHeads", motion._clean(
            "hammer FakeHeads for the early grand actions"))
        self.assertEqual(
            "fortepianomaking glows leathering hammer heads for "
            "early grand actions",
            motion._clean("fortepianomaking glows leathering hammer "
                          "heads for early grand actions"))

if __name__ == "__main__":
    unittest.main()
