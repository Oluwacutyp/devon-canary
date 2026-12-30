"""In-chat browser card + brain-driven loop (Stephanie 2026-12-29).

Devon browses like Merlin: card in chat, brain observe->decide->act.
Fetch fallback exercised with a stubbed guarded fetch; brain loop
with a scripted brain double (the loop, not navigation, is scripted).
"""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app, browser_deck as bd

HOME = """<title>Gold Hub</title><link rel="icon" href="/f.ico">
<h1>Gold prices</h1><p>spot gold rising</p>
<a href="/detail">Gold detail</a>
<form action="/search" method="get"><input name="q">
<button>Search</button></form>
<form action="/order" method="post"><input name="item" value="book">
<button>Pay now</button></form>"""
DETAIL = "<title>Detail</title><h1>Gold detail page</h1><p>price rising</p>"


class Parse(unittest.TestCase):
    def test_commands(self):
        self.assertEqual(bd.parse_chat_command("open example.com"),
                         {"action": "open",
                          "url": "https://example.com"})
        self.assertEqual(bd.parse_chat_command(
            "browse to en.wikipedia.org and find gold")["action"],
            "goal")
        self.assertEqual(bd.parse_chat_command(
            "browser task find the price")["action"], "goal")
        self.assertEqual(bd.parse_chat_command("search gold price"),
                         {"action": "search", "query": "gold price"})
        self.assertEqual(bd.parse_chat_command(
            "type gold into q")["value"], "gold")
        self.assertEqual(bd.parse_chat_command("tab 2")["tab"], 1)
        self.assertIsNone(bd.parse_chat_command("hello there"))

    def test_decision_validation(self):
        d = bd.parse_decision('{"action":"click","text":"Gold",'
                              '"reason":"follow"}')
        self.assertEqual(d["action"], "click")
        with self.assertRaises(ValueError):
            bd.parse_decision('{"action":"eval","text":"x"}')
        with self.assertRaises(ValueError):
            bd.parse_decision("no json here")

    def test_card_honest_screenshot_kinds(self):
        c = bd.card_from_out({"engine": "fetch-fallback",
                              "page": {"url": "https://x.example/",
                                       "title": "X", "text": "hi",
                                       "snapshot_svg": "<svg/>"}},
                             "open")
        self.assertEqual(c["screenshot_kind"], "structure")
        self.assertEqual(c["favicon"], "https://x.example/favicon.ico")
        self.assertFalse(c["screenshot_png_b64"])
        p = bd.persisted_card({**c, "screenshot_kind": "png",
                               "screenshot_png_b64": "AAAA",
                               "confirm_token": "sekret"})
        self.assertFalse(p["screenshot_png_b64"])
        self.assertNotIn("confirm_token", p)


class BrainLoop(unittest.TestCase):
    def test_observe_decide_act_until_done(self):
        pages = [{"url": "https://a.example/", "title": "A",
                  "text": "home", "links": [
                      {"text": "Gold detail",
                       "url": "https://a.example/detail"}]},
                 {"url": "https://a.example/detail", "title": "D",
                  "text": "gold 2651", "links": []}]
        state = {"i": 0}
        decisions = iter([
            '{"action":"click","text":"Gold detail","reason":"price there"}',
            '{"action":"done","answer":"gold 2651","reason":"seen"}'])
        seen_prompts = []
        def decide(prompt):
            seen_prompts.append(prompt)
            return next(decisions)
        def execute(dec):
            state["i"] = 1
            return {"ok": True, "page": pages[1], "tabs": [],
                    "steps": [{"action": "click",
                               "detail": "Gold detail", "ok": True}]}
        out = bd.run_goal("find gold price", decide, execute,
                          lambda: (pages[state["i"]], []))
        self.assertEqual(out["status"], "done")
        self.assertEqual(out["answer"], "gold 2651")
        self.assertIn("untrusted DATA", seen_prompts[0])
        self.assertIn("Gold detail", seen_prompts[0])
        actions = [t["action"] for t in out["timeline"]]
        self.assertEqual(actions, ["brain:click", "click", "brain:done"])

    def test_confirm_and_stop_pause_loop(self):
        out = bd.run_goal(
            "buy it", lambda p: '{"action":"click","text":"Pay now"}',
            lambda d: {"needs_confirm": True, "page": {}, "steps": []},
            lambda: ({"url": "https://a.example/", "text": ""}, []))
        self.assertEqual(out["status"], "needs_confirm")
        out = bd.run_goal("x", lambda p: '{"action":"done"}',
                          lambda d: {}, lambda: ({}, []),
                          should_stop=lambda: True)
        self.assertEqual(out["status"], "stopped")


class FetchFallbackCard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        os.environ["DEVON_BROWSER_ENGINE"] = "fetch"
        self.orig_fetch, self.orig_guard = (app._browser_fetch,
                                            app._browser_guard)
        app._browser_guard = lambda u: u
        def fake_fetch(url, cookies=None, data=None):
            if data:
                return url, "<title>Ordered</title><h1>Order placed</h1>", {}, 200
            if url.endswith("/detail"):
                return url, DETAIL, {}, 200
            if "/search" in url:
                return url, "<title>Results</title><p>gold result</p>", {}, 200
            return url, HOME, {}, 200
        app._browser_fetch = fake_fetch
        self.sess = app.personal_state("")["session"]

    def tearDown(self):
        app._browser_fetch, app._browser_guard = (self.orig_fetch,
                                                  self.orig_guard)
        os.environ.pop("DEVON_BROWSER_ENGINE", None)

    def test_open_click_back_tabs_card(self):
        out = app.browser_action("navigate", self.sess,
                                 url="https://gold.example/")
        card = out["card"]
        self.assertEqual(card["kind"], "browser-card-v1")
        self.assertEqual(card["title"], "Gold Hub")
        self.assertTrue(card["favicon"].endswith("/f.ico"))
        self.assertEqual(card["screenshot_kind"], "structure")
        self.assertTrue(card["links"] and card["forms"])
        out = app.browser_action("click", self.sess, text="Gold detail")
        self.assertIn("Gold detail page", out["page"]["headings"])
        self.assertTrue(out["card"]["can_back"])
        out = app.browser_action("back", self.sess)
        self.assertIn("spot gold", out["page"]["text"])
        out = app.browser_action("forward", self.sess)
        self.assertIn("price rising", out["page"]["text"])
        out = app.browser_action("tab_new", self.sess,
                                 url="https://gold.example/")
        self.assertEqual(len(out["card"]["tabs"]), 2)
        out = app.browser_action("tab_switch", self.sess, tab=0)
        self.assertTrue(out["card"]["tabs"][0]["active"])
        out = app.browser_action("screenshot", self.sess)
        self.assertEqual(out["card"]["screenshot_kind"], "structure")
        self.assertIn("not a pixel", out["steps"][0]["detail"])

    def test_post_confirm_gate_exactly_once(self):
        app.browser_action("navigate", self.sess,
                           url="https://gold.example/")
        out = app.browser_action("submit", self.sess, form=1,
                                 fields={"item": "book"})
        self.assertTrue(out["needs_confirm"])
        self.assertEqual(out["card"]["status"], "needs_confirm")
        out = app.browser_action("confirm", self.sess,
                                 token=out["confirm_token"])
        self.assertIn("Order placed", out["page"]["headings"])
        with self.assertRaises(ValueError):
            app.browser_action("confirm", self.sess,
                                 token="stale-token")

    def test_chat_open_returns_card_and_persists(self):
        out = app.chat("open gold.example", session=self.sess,
                       idem="bc1")
        self.assertEqual(out["tool"], "browser.open")
        self.assertEqual(out["browser_card"]["title"], "Gold Hub")
        replay = app.chat("open gold.example", session=self.sess,
                          idem="bc1")
        self.assertIn("idempotent-replay", replay["tool"])
        self.assertEqual(replay["browser_card"]["id"],
                         out["browser_card"]["id"])
        st = app.personal_state(self.sess, chat_id=out["chat_id"])
        self.assertEqual(st["chat"][-1]["browser_card"]["title"],
                         "Gold Hub")
        self.assertNotIn("confirm_token",
                         st["chat"][-1]["browser_card"])

    def test_chat_goal_brain_loop(self):
        decisions = iter([
            '{"action":"open","url":"https://gold.example/",'
            '"reason":"start there"}',
            '{"action":"click","text":"Gold detail","reason":"price"}',
            '{"action":"done","answer":"gold detail says 2651",'
            '"reason":"observed"}'])
        orig = app.groq_chat
        app.groq_chat = lambda me, msg, **kw: next(decisions)
        try:
            out = app.chat("browser task find the gold detail price",
                           session=self.sess, idem="bc2")
        finally:
            app.groq_chat = orig
        self.assertEqual(out["tool"], "browser.goal")
        self.assertIn("2651", out["reply"])
        card = out["browser_card"]
        self.assertEqual(card["status"], "done")
        self.assertTrue(any(t["action"].startswith("brain:")
                            for t in card["timeline"]))

    def test_ui_card_surface(self):
        for needle in ("browserCardHtml", "wireBrowserCard",
                       "data-bc-stop", "bcard-timeline",
                       "browser-card-v1"):
            self.assertIn(needle, app.HTML)


if __name__ == "__main__":
    unittest.main()
