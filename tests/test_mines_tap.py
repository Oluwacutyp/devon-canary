"""Owner screenshot: Mines text board -> real tappable mechanics."""
import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class MinesTap(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid = app.chat("hi")["state"]["session"]

    def act(self, action, **kw):
        return app.game_action(action, self.sid, **kw)

    def test_tap_flow_start_pick_cashout_persisted_no_bomb_leak(self):
        r = self.act("mines_start", bet=100, mines=3)
        g = r["state"]["game"]; m = g["mines"]
        self.assertTrue(m["active"]); self.assertEqual(m["bet"], 100)
        self.assertEqual(m["mines"], 3); self.assertEqual(m["picked"], [])
        self.assertNotIn("bombs", m, "hidden mines must not leak to client")
        self.assertGreater(m["next_mult"], 1)
        bal_after_bet = r["state"]["wallet"]
        # tap tiles via API until safe pick then cash out (or boom)
        for tile in range(1, 26):
            r = self.act("mines_pick", tile=tile)
            m = r["state"]["game"]["mines"]
            if not m["active"]:
                self.assertEqual(m["outcome"], "boom")
                self.assertEqual(len(m["bombs"]), 3, "reveal after boom")
                break
            if m["picked"]:
                self.assertGreater(m["mult"], 1)
                self.assertEqual(m["cashout"], int(100 * m["mult"]))
                r = self.act("mines_cashout")
                m = r["state"]["game"]["mines"]
                self.assertFalse(m["active"]); self.assertEqual(m["outcome"], "cashout")
                self.assertEqual(r["state"]["wallet"], bal_after_bet + m["win"])
                break
        # persisted: fresh state read keeps last result
        st = app.personal_state(self.sid)
        self.assertEqual(st["game"]["mines"]["outcome"], m["outcome"])

    def test_chat_mines_no_text_pick_suggestions(self):
        r = app.chat("mines 100 3", self.sid)
        self.assertTrue(r["state"]["game"]["mines"]["active"])
        for s in r["suggestions"]:
            self.assertNotRegex(s.lower(), r"^pick \d+$")

    def test_other_games_tap_actions(self):
        r = self.act("slots", bet=50, qty=3)
        self.assertEqual(len(r["state"]["game"]["last"]["spins"]), 3)
        r = self.act("duel", bet=50)
        last = r["state"]["game"]["last"]
        self.assertEqual(len(last["you"]), 2); self.assertEqual(len(last["devon"]), 2)
        r = self.act("guess_start")
        self.assertTrue(r["state"]["game"]["guess"]["active"])
        self.assertNotIn("n", r["state"]["game"]["guess"])
        r = self.act("guess", num=50)
        self.assertIn(r["state"]["game"]["last"]["kind"], ("guess",))

    def test_ui_board_page_sounds_haptics(self):
        src = open(os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "app.py")).read()
        for marker in ('id="page-game"', "data-mines-board", "mines-tile",
                       "gameGo(", "navigator.vibrate", "AudioContext",
                       '"/api/game"', "game-v3-tap"):
            self.assertTrue(marker in src, marker)

if __name__ == "__main__":
    unittest.main()
