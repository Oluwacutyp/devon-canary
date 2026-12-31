"""fix93: quests/mines/guess forged-state bounds.

Defects pinned: fix85/88/90 capped inventory/tickets/pool,
wallet/XP and streak/stats, but quests/mines/guess state still
passed forged or corrupt values unbounded: a forged quest
reward of 10**12 (or 10k forged quest items) claimed straight
to the wallet cap, a forged Mines bet of 10**12 cashed out
unbounded, corrupt mines/guess state (string bet/picked/tries)
crashed pick/start/guess, a zero-mine board paid out, and
negative guess tries printed "-99 tries" with max prize.
Fix sanitises quests/mines/guess on every _game access and
before mines/guess entry points (known quest ids only, reward
capped, bet capped at level bet-cap, board shape validated,
guess number/tries/range bounded; legit play unchanged,
restart-safe via next save).
"""
import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

REWARD_CAP = 100000

def fresh(bal=2500):
    me = {"wallet": {"balance": bal, "history": []}}
    return me, app._game(me)

def today(me):
    return app._local_now(me)[0].strftime("%Y-%m-%d")

class QuestsFix93(unittest.TestCase):
    def test_forged_quest_reward_bounded(self):
        me, g = fresh()
        g["quests"] = {"date": today(me), "claimed": [], "items": [
            {"id": "play3", "label": "x", "need": 3, "have": 3,
             "reward": 10 ** 12}]}
        out, _ = app._game_command(me, "claim quests", "claim quests")
        self.assertLessEqual(me["wallet"]["balance"], 2500 + REWARD_CAP + 200)
        self.assertNotIn("1,000,000,000,000", out)

    def test_forged_quest_items_bounded(self):
        me, g = fresh()
        g["quests"] = {"date": today(me), "claimed": "play3", "items": [
            {"id": "q%d" % i, "label": "x" * 5000, "need": 1,
             "have": 1, "reward": 100} for i in range(10000)]}
        app._game(me)
        q = g["quests"]
        self.assertLessEqual(len(q["items"]), 3)
        self.assertIsInstance(q["claimed"], list)
        out = app._game_hub(me, g)  # must not raise / flood
        self.assertLess(len(out), 5000)
        app._game_command(me, "claim quests", "claim quests")
        self.assertLessEqual(me["wallet"]["balance"], 2500 + 3 * REWARD_CAP + 200)

    def test_corrupt_quest_fields_no_crash(self):
        me, g = fresh()
        g["quests"] = {"date": today(me), "claimed": [42, None], "items": [
            {"id": "play3", "label": None, "need": "3",
             "have": "many", "reward": "rich"},
            "junk", {"id": "win1", "have": True, "need": -1,
                      "reward": -50}]}
        surf = app._game_surface(me)  # must not raise
        for it in surf["quests"]:
            self.assertIsInstance(it["have"], int)
            self.assertIsInstance(it["need"], int)
            self.assertTrue(0 <= it["reward"] <= REWARD_CAP)
            self.assertLessEqual(it["have"], it["need"])

    def test_forged_mines_bet_bounded(self):
        me, g = fresh()
        g["mines"] = {"bet": 10 ** 12, "mines": 1,
                      "picked": [1, 2, 3, 4, 5], "bombs": [25]}
        out = app._mines_cashout(me, g)
        self.assertLessEqual(g["mines_last"]["bet"], app._bet_cap(g))
        self.assertLess(me["wallet"]["balance"], 100000)
        self.assertNotIn("1,000,000,000,000", out)

    def test_corrupt_mines_no_crash_no_mint(self):
        for bad in ("running", {"bet": "lots", "mines": "many",
                                "picked": "abc", "bombs": None},
                    {"bet": 100, "mines": 0, "picked": list(range(1, 25)),
                     "bombs": []},
                    {"bet": -100, "mines": 3, "picked": [1],
                     "bombs": [2, 3, 4]},
                    {"bet": 100, "mines": 3, "picked": [1, 1, 99, "x"],
                     "bombs": [1, 2]}):
            me, g = fresh()
            g["mines"] = bad
            app._game(me)
            bal = me["wallet"]["balance"]
            app._mines_pick(me, g, 1)       # must not raise
            app._mines_cashout(me, g)       # must not raise
            app._mines_start(me, g, 100, 3)  # must not raise
            surf = app._game_surface(me)    # must not raise
            self.assertLessEqual(me["wallet"]["balance"], bal + 100000)
            self.assertIsInstance(surf["mines"], dict)

    def test_forged_guess_bounded(self):
        me, g = fresh()
        g["guess"] = {"n": 50, "tries": -100, "lo": 1, "hi": 100}
        out = app._guess(me, g, 50)
        self.assertNotIn("-99", out)
        self.assertLessEqual(me["wallet"]["balance"], 2500 + 500)
        for bad in ({"n": "50", "tries": "many", "lo": "x", "hi": None},
                    {"n": 10 ** 9, "tries": 0, "lo": 1, "hi": 100},
                    {"n": 0, "tries": True, "lo": 90, "hi": 10},
                    "running"):
            me, g = fresh()
            g["guess"] = bad
            app._game(me)
            app._guess(me, g, 50)  # must not raise
            surf = app._game_surface(me)
            self.assertTrue(1 <= surf["guess"]["lo"] <= surf["guess"]["hi"] <= 100)
            self.assertGreaterEqual(surf["guess"]["tries"], 0)

    def test_legit_play_unchanged(self):
        me, g = fresh(100000)
        app._quests(me, g)
        app._quest_progress(me, g, "play3", 3)
        out, _ = app._game_command(me, "claim quests", "claim quests")
        self.assertIn("Claimed 1 quest", out)
        out = app._mines_start(me, g, 100, 3)
        self.assertIn("Mines:", out)
        safe = next(i for i in range(1, 26) if i not in g["mines"]["bombs"])
        out = app._mines_pick(me, g, safe)
        self.assertIn("Safe!", out)
        out = app._mines_cashout(me, g)
        self.assertIn("Cashed out", out)
        app._guess(me, g, None)
        n = g["guess"]["n"]
        out = app._guess(me, g, n)
        self.assertIn("correct in 1 tries", out)

if __name__ == "__main__":
    unittest.main()
