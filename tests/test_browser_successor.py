"""Browser successor gaps (Stephanie 2026-12-29): click/type by
label, hover/drag/select/checkbox/upload/key, viewport/scroll,
real takeover/handback, per-tab url/favicon/loading, receipt
before/after/intent, compact card. Fetch engine + deck exercised
offline; CDP paths share the same action names/card shape."""
import base64, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app, browser_deck as bd

HOME = """<title>Shop</title><link rel="icon" href="/f.ico">
<h1>Shop</h1><p>goods</p><a href="/detail">Detail</a>
<div>Card</div><div>Bin</div>
<form action="/order" method="post">
<label for="city">City</label>
<select id="city" name="city"><option value="lag">Lagos</option>
<option value="abj">Abuja</option></select>
<label for="agree">I agree</label>
<input id="agree" type="checkbox" name="agree">
<label for="doc">Receipt file</label>
<input id="doc" type="file" name="doc" accept=".pdf">
<label for="note">Note</label>
<input id="note" name="note" placeholder="Note">
<button>Pay now</button></form>"""
DETAIL = "<title>Detail</title><h1>Detail page</h1>"


class ParseDecide(unittest.TestCase):
    def test_new_commands(self):
        self.assertEqual(bd.parse_chat_command("hover Menu")["action"],
                         "hover")
        d = bd.parse_chat_command("drag Card to Bin")
        self.assertEqual((d["text"], d["target"]), ("Card", "Bin"))
        d = bd.parse_chat_command("select Lagos in City")
        self.assertEqual((d["value"], d["text"]), ("Lagos", "City"))
        self.assertFalse(bd.parse_chat_command("uncheck I agree")
                         ["checked"])
        self.assertEqual(bd.parse_chat_command("press ArrowDown")
                         ["key"], "ArrowDown")
        self.assertEqual(bd.parse_chat_command("take over")["action"],
                         "takeover")
        self.assertEqual(bd.parse_chat_command("resume devon")
                         ["action"], "resume")

    def test_brain_new_actions(self):
        for raw in ('{"action":"hover","text":"Menu"}',
                    '{"action":"select","text":"City","value":"Lagos"}',
                    '{"action":"check","text":"I agree"}',
                    '{"action":"key","key":"Tab"}',
                    '{"action":"drag","text":"Card","target":"Bin"}'):
            self.assertTrue(bd.parse_decision(raw)["action"])
        with self.assertRaises(ValueError):
            bd.parse_decision('{"action":"drag","text":"Card"}')

    def test_card_enrichment(self):
        c = bd.card_from_out({
            "engine": "cdp-chrome",
            "page": {"url": "https://x.example/", "title": "X",
                     "ready": "loading", "scroll_y": 450,
                     "viewport": {"scroll_y": 450, "width": 1280,
                                  "height": 900, "doc_height": 1800},
                     "elements": [{"label": "City", "tag": "select",
                                   "type": "select", "name": "city",
                                   "visible": True,
                                   "options": [{"value": "lag",
                                                "label": "Lagos",
                                                "selected": True}]}]},
            "tabs": [{"url": "https://x.example/", "title": "X",
                      "active": True, "loading": True,
                      "scroll_y": 450}],
            "steps": [{"action": "click", "detail": "click Detail",
                       "intent": "open detail",
                       "before": "https://x.example/",
                       "after": "https://x.example/detail",
                       "tab": 0, "t": "t", "ms": 12, "hash": "h"}],
            "takeover": {"url": "https://x.example/",
                         "shared_session": True,
                         "instructions": "drive"}}, "click")
        self.assertEqual(c["viewport"]["scroll_pct"], 50)
        self.assertTrue(c["loading"])
        self.assertTrue(c["tabs"][0]["favicon"].endswith("/favicon.ico"))
        self.assertTrue(c["tabs"][0]["loading"])
        self.assertEqual(c["timeline"][0]["before"],
                         "https://x.example/")
        self.assertEqual(c["timeline"][0]["intent"], "open detail")
        self.assertTrue(c["takeover"]["shared_session"])
        self.assertEqual(c["elements"][0]["options"][0]["label"],
                         "Lagos")


class FetchSuccessor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        os.environ["DEVON_BROWSER_ENGINE"] = "fetch"
        self.orig = (app._browser_fetch, app._browser_guard)
        app._browser_guard = lambda u: u
        self.posts = []
        def fake_fetch(url, cookies=None, data=None):
            if data:
                self.posts.append((url, data))
                return url, "<title>Done</title><h1>Done</h1>", {}, 200
            if url.endswith("/detail"):
                return url, DETAIL, {}, 200
            return url, HOME, {}, 200
        app._browser_fetch = fake_fetch
        self.sess = app.personal_state("")["session"]
        app.browser_action("navigate", self.sess,
                           url="https://shop.example/")

    def tearDown(self):
        app._browser_fetch, app._browser_guard = self.orig
        os.environ.pop("DEVON_BROWSER_ENGINE", None)

    def test_label_select_check_type_key(self):
        out = app.browser_action("select", self.sess, text="City",
                                 value="Lagos")
        self.assertIn("select Lagos in City", out["steps"][0]["detail"])
        self.assertEqual(out["steps"][0]["before"],
                         "https://shop.example/")
        self.assertTrue(out["steps"][0]["intent"])
        out = app.browser_action("check", self.sess, text="I agree")
        self.assertIn("check I agree", out["steps"][0]["detail"])
        out = app.browser_action("type", self.sess, text="Note",
                                 value="hello", submit=False)
        self.assertIn("typed into Note", out["steps"][0]["detail"])
        out = app.browser_action("key", self.sess, key="ArrowDown")
        self.assertIn("key ArrowDown", out["steps"][0]["detail"])
        self.assertGreater(out["card"]["viewport"]["scroll_y"], 0)
        out = app.browser_action("hover", self.sess, text="Detail")
        self.assertEqual(out["hovered"], "Detail")
        out = app.browser_action("drag", self.sess, text="Detail",
                                 target="Pay now")
        self.assertIn("drag Detail to Pay now",
                      out["steps"][0]["detail"])

    def test_submit_merges_persisted_state(self):
        app.browser_action("select", self.sess, text="City",
                           value="Abuja")
        app.browser_action("check", self.sess, text="I agree")
        out = app.browser_action("submit", self.sess, form=0,
                                 fields={})
        self.assertTrue(out["needs_confirm"])
        out = app.browser_action("confirm", self.sess,
                                 token=out["confirm_token"])
        body = self.posts[-1][1].decode()
        self.assertIn("city=abj", body)
        self.assertIn("agree=on", body)

    def test_upload_confirm_gate_multipart(self):
        out = app.browser_action(
            "upload", self.sess, text="Receipt file",
            fields={"filename": "r.pdf",
                    "content_b64": base64.b64encode(b"PDF!").decode()})
        self.assertTrue(out["needs_confirm"])
        self.assertIn("upload r.pdf", out["confirm_label"])
        out = app.browser_action("confirm", self.sess,
                                 token=out["confirm_token"])
        self.assertIn("confirmed upload r.pdf",
                      out["steps"][0]["detail"])
        self.assertIn(b"PDF!", self.posts[-1][1])
        self.assertIn(b'name="doc"', self.posts[-1][1])

    def test_takeover_shared_session_handback(self):
        out = app.browser_action("takeover", self.sess)
        self.assertTrue(out["card"]["takeover"]["shared_session"])
        # owner drives same session while paused
        out = app.browser_action("select", self.sess, text="City",
                                 value="Lagos")
        self.assertIn("select Lagos", out["steps"][0]["detail"])
        with self.assertRaises(ValueError):
            app.browser_action("navigate", self.sess,
                               url="https://shop.example/detail")
        out = app.browser_action("resume", self.sess)
        self.assertIn("resumed after takeover",
                      out["steps"][0]["detail"])
        out = app.browser_action("navigate", self.sess,
                                 url="https://shop.example/detail")
        self.assertIn("Detail page", out["page"]["headings"])

    def test_chat_new_commands_and_ui(self):
        out = app.chat("browser select Lagos in City",
                       session=self.sess, idem="bs1")
        self.assertEqual(out["tool"], "browser.select")
        self.assertIsNotNone(out["browser_card"])
        for needle in ("data-bc-select", "data-bc-check",
                       "data-bc-upload", "data-bc-key", "bcard-vp",
                       "bcard-tabwrap", "Take over", "Resume Devon"):
            self.assertIn(needle, app.HTML)


if __name__ == "__main__":
    unittest.main()
