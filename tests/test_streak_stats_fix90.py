"""fix90: streak/stats forged bounds.

Defects pinned: fix85 capped inventory/tickets/pool and fix88
wallet/XP, but streak and stats still passed forged/corrupt
state unbounded into the surface, hub, charts and persisted
home: 10**12-day streak shown verbatim, string streak crashed
_touch_streak, negative/bool/float streak persisted, forged
last_play (huge/non-string) consumed a streak freeze, stats
with 10**30 counters / 100k huge keys persisted whole, string
slots counter crashed Slots, non-dict stats crashed the
surface, and forged earned_today counters (string/negative)
crashed or inflated the fix72 Guess daily caps. Fix sanitises
streak/stats/earned_today on every _game access (caps named,
legit values unchanged, restart-safe via next save).
"""
import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

STREAK_CAP = 3650
STAT_CAP = 10 ** 9

def fresh(bal=2500):
    me = {"wallet": {"balance": bal, "history": []}}
    return me, app._game(me)

class StreakStatsFix90(unittest.TestCase):
    def test_forged_huge_streak_and_stats_sanitised(self):
        me, g = fresh()
        g["streak"] = 10 ** 12
        g["stats"] = {"slots": 10 ** 30, "duel": -(10 ** 9)}
        surf = app._game_surface(me)
        self.assertLessEqual(surf["streak"], STREAK_CAP)
        self.assertLessEqual(surf["stats"]["slots"], STAT_CAP)
        self.assertGreaterEqual(surf["stats"]["duel"], 0)
        out, _ = app._game_command(me, "/game", "/game")
        self.assertIn("Devon Arcade", out)
        self.assertNotIn(str(10 ** 12), out)

    def test_corrupt_streak_does_not_crash(self):
        for streak in ("many", True, -99, 12.9, None, [1], {"d": 1}):
            me, g = fresh()
            g["streak"] = streak
            g["last_play"] = "2000-01-01"
            g["inventory"] = ["streak freeze"]
            app._touch_streak(me, g)  # must not raise
            self.assertIsInstance(g["streak"], int)
            self.assertGreaterEqual(g["streak"], 0)
            self.assertLessEqual(g["streak"], STREAK_CAP)
            surf = app._game_surface(me)
            self.assertIsInstance(surf["streak"], int)

    def test_forged_last_play_bounded_no_freeze_theft(self):
        me, g = fresh()
        g["streak"] = 5
        g["inventory"] = ["streak freeze"]
        for bad in ("x" * 100000, ["2026-01-01"], {"d": 1}, 20260101,
                    "not-a-date", "2026-13-45"):
            g["last_play"] = bad
            g["inventory"] = ["streak freeze"]
            app._game(me)
            self.assertIsInstance(g["last_play"], str)
            self.assertLessEqual(len(g["last_play"]), 10)
            app._touch_streak(me, g)  # must not raise / steal freeze
            self.assertEqual(g["inventory"].count("streak freeze"), 1)

    def test_forged_stats_bounded(self):
        me, g = fresh()
        g["stats"] = {("k%d" % i) + "x" * 5000: 10 ** 30
                      for i in range(100000)}
        app._game(me)
        self.assertIsInstance(g["stats"], dict)
        self.assertLessEqual(len(g["stats"]), 32)
        self.assertTrue(all(isinstance(k, str) and len(k) <= 40
                            for k in g["stats"]))
        self.assertTrue(all(isinstance(v, int) and 0 <= v <= STAT_CAP
                            for v in g["stats"].values()))
        for bad in ("lots", [("slots", 3)], 42, None):
            g["stats"] = bad
            surf = app._game_surface(me)  # must not raise
            self.assertIsInstance(surf["stats"], dict)

    def test_string_slots_counter_and_earned_today(self):
        me, g = fresh(100000)
        g["stats"] = {"slots": "many"}
        out = app._slots(me, g, 10, 1)  # must not raise
        self.assertIsInstance(g["stats"]["slots"], int)
        self.assertGreaterEqual(g["stats"]["slots"], 1)
        today = app._local_now(me)[0].strftime("%Y-%m-%d")
        g["earned_today"] = {"date": today, "guess_prize": "rich",
                             "guess_xp": -(10 ** 6)}
        app._game(me)
        e = g["earned_today"]
        self.assertIsInstance(e["guess_prize"], int)
        self.assertTrue(0 <= e["guess_prize"] <= 500)
        self.assertTrue(0 <= e["guess_xp"] <= 30)

    def test_legit_streak_stats_unchanged(self):
        me, g = fresh()
        g["streak"] = 8
        g["stats"] = {"slots": 123, "duel": 4}
        app._game(me)
        self.assertEqual(g["streak"], 8)
        self.assertEqual(g["stats"], {"slots": 123, "duel": 4})
        yest = (app._local_now(me)[0]
                - app.datetime.timedelta(days=1)).strftime("%Y-%m-%d")
        g["last_play"] = yest
        note = app._touch_streak(me, g)
        self.assertEqual(g["streak"], 9)
        self.assertIn("9 day(s)", note)
        surf = app._game_surface(me)
        self.assertEqual(surf["streak"], 9)
        self.assertEqual(surf["stats"]["slots"], 123)

if __name__ == "__main__":
    unittest.main()
