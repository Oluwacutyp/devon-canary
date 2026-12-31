"""fix72: Devon Arcade/Arena loop breaker.

No named Arena feature exists in devon-canary (full-tree audit);
the arcade loop is Mines/Slots/Duel/Orb/Guess + quests/shop.
Defects pinned: Guess free-money farm, Mines all-safe crash +
silent restart forfeit, quest streak-bonus split-claim, Slots
silent quantity reduction.
"""
import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

def fresh(bal=1000):
    me = {"wallet": {"balance": bal, "history": []}}
    return me, app._game(me)

def solve_guess(me, g):
    app._guess(me, g, None)
    for _ in range(20):
        cur = g.get("guess")
        if not cur:
            return
        app._guess(me, g, (cur["lo"] + cur["hi"]) // 2)
    raise AssertionError("guess never resolved")

class ArenaLoopFix72(unittest.TestCase):
    def test_guess_prize_daily_capped_not_farmable(self):
        me, g = fresh(0)
        solve_guess(me, g)
        first = me["wallet"]["balance"]
        self.assertGreater(first, 0)
        self.assertLessEqual(first, 500)
        for _ in range(4):
            solve_guess(me, g)
        self.assertLessEqual(me["wallet"]["balance"], 500,
                             "guess loop minted past daily cap")

    def test_guess_out_of_range_and_restart_do_not_consume_or_reroll(self):
        me, g = fresh(0)
        app._guess(me, g, None)
        n, tries = g["guess"]["n"], g["guess"]["tries"]
        out = app._guess(me, g, 1000000)
        self.assertEqual(g["guess"]["tries"], tries)
        self.assertIn("1-100", out)
        app._guess(me, g, None)
        self.assertEqual(g["guess"]["n"], n, "restart rerolled active guess")

    def test_mines_all_safe_clears_without_crash_and_cashout_pays(self):
        me, g = fresh(10000)
        app._mines_start(me, g, 100, 3)
        bombs = list(g["mines"]["bombs"])
        out = ""
        for tile in range(1, 26):
            if tile not in bombs:
                out = app._mines_pick(me, g, tile)
        self.assertIn("cash out", out.lower())
        pub = app._mines_public(g)
        self.assertEqual(pub["safe_left"], 0)
        self.assertGreater(pub["cashout"], 100)
        bal = me["wallet"]["balance"]
        out = app._mines_cashout(me, g)
        self.assertIn("cashed", out.lower())
        self.assertGreater(me["wallet"]["balance"], bal)

    def test_mines_restart_refused_no_silent_forfeit(self):
        me, g = fresh(1000)
        app._mines_start(me, g, 100, 3)
        bal, active = me["wallet"]["balance"], dict(g["mines"])
        out = app._mines_start(me, g, 100, 3)
        self.assertEqual(me["wallet"]["balance"], bal)
        self.assertEqual(g["mines"]["bet"], active["bet"])
        self.assertEqual(g["mines"]["bombs"], active["bombs"])
        self.assertIn("already", out.lower())

    def test_quest_streak_bonus_once_despite_split_claims(self):
        me, g = fresh(0)
        g["streak"] = 8
        q = app._quests(me, g)
        rewards = sum(it["reward"] for it in q["items"])
        for it in q["items"]:
            it["have"] = 0
        for it in q["items"]:
            it["have"] = it["need"]
            app._game_command(me, "claim quests", "claim quests")
        self.assertEqual(me["wallet"]["balance"], rewards + 200)

    def test_slots_unaffordable_qty_refused_not_silently_reduced(self):
        me, g = fresh(150)
        out = app._slots(me, g, 100, 5)
        self.assertEqual(me["wallet"]["balance"], 150)
        self.assertNotIn("won 🪙", out)
        self.assertIn("afford", out.lower())

if __name__ == "__main__":
    unittest.main()
