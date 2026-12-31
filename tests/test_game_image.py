"""Owner 09:08: reasonable game (not daily-claim crap) + free no-key image gen."""
import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class GameImage(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid = app.chat("hi")["state"]["session"]

    def say(self, msg): return app.chat(msg, self.sid)

    def test_daily_is_quests_not_flat_claim(self):
        r = self.say("daily")
        self.assertIn("quest", r["reply"].lower())
        self.assertNotIn("+2,500", r["reply"])
        bal = r["state"]["wallet"]
        r2 = self.say("claim daily")
        # nothing earned yet -> no free coins
        self.assertEqual(r2["state"]["wallet"], bal)
        self.assertIn("quest", r2["reply"].lower())

    def test_game_hub_progression_and_discovery(self):
        r = self.say("/game")
        for word in ("Mines", "Slots", "Duel", "Level", "quest", "shop"):
            self.assertIn(word.lower(), r["reply"].lower())
        self.assertTrue(r["suggestions"], "next-action buttons")
        self.assertIn("game", r["state"])
        self.assertEqual(r["state"]["game"]["level"], 1)

    def test_slots_honest_odds_quantity_and_cap(self):
        r = self.say("slots odds")
        self.assertIn("RTP", r["reply"])
        r = self.say("slots 100 x5")
        self.assertIn("5 spins", r["reply"])
        self.assertGreater(r["state"]["game"]["xp"], 0)
        big = self.say("slots 999999")
        self.assertIn("cap", big["reply"].lower())

    def test_mines_real_gameplay_cashout(self):
        r = self.say("mines 100 3")
        self.assertIn("cash out", r["reply"].lower())
        self.assertTrue(r["suggestions"])
        # pick tiles until cashout possible or mine; use internal state via chat only
        for tile in range(1, 26):
            r = self.say(f"pick {tile}")
            if "mine" in r["reply"].lower() and "boom" in r["reply"].lower():
                break
            if "cash" in r["reply"].lower():
                r = self.say("cash out")
                self.assertIn("cashed", r["reply"].lower())
                break
        else:
            self.fail("mines never resolved")

    def test_duel_and_shop_economy_connected(self):
        r = self.say("duel 100")
        self.assertIn("Devon rolled", r["reply"])
        r = self.say("game shop")
        self.assertIn("coins", r["reply"])
        bal = r["state"]["wallet"]
        r = self.say("buy streak freeze")
        if bal >= 500:
            self.assertLess(r["state"]["wallet"], bal)
            self.assertIn("streak freeze", str(r["state"]["game"]["inventory"]).lower())

    def test_image_gen_free_ladder_gallery_artifact(self):
        calls = []
        def fake_fetch(url, timeout=30):
            calls.append(url)
            return b"\xff\xd8\xff\xe0fakejpeg", "image/jpeg"
        old = app._image_fetch
        app._image_fetch = fake_fetch
        try:
            r = self.say("generate image of a purple robot ninja, anime style, portrait")
        finally:
            app._image_fetch = old
        self.assertIn("pollinations", calls[0])
        self.assertIn("data:image/jpeg;base64,", r["reply"])
        arts = [a for a in r["state"]["artifacts"] if a.get("kind") == "image"]
        self.assertTrue(arts, "gallery artifact saved")
        self.assertTrue(r["suggestions"])

    def test_image_fallback_honest_when_free_limit(self):
        def boom(url, timeout=30):
            raise app.ImageGenError("free limit reached, retry after 35s")
        old = app._image_fetch
        app._image_fetch = boom
        try:
            r = self.say("draw a golden city at dawn")
        finally:
            app._image_fetch = old
        # honest: names the limit and the fallback source, still gives an image
        self.assertIn("free limit", r["reply"].lower())
        self.assertIn("data:image/svg+xml;base64,", r["reply"])
        self.assertIn("fallback", r["reply"].lower())

    def test_health_and_ui_markers(self):
        src = open(os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "app.py")).read()
        self.assertIn('"game": "game-v2', src)
        self.assertIn('"image_gen": "free-ladder-v1', src)
        self.assertIn('id="gamebtn"', src)
        self.assertIn('id="imagebtn"', src)
        self.assertNotIn("Claim daily 2,500 coins", app._HTML_SHELL+app.SW_JS)

if __name__ == "__main__":
    unittest.main()
