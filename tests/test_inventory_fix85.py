"""fix85: inventory/ticket stack growth + forged-state sanitisation.

Defects pinned: shop buys appended inventory/tickets without any
cap; re-buying an already-owned title charged full price again;
corrupt/forged game state (string inventory, string tickets,
200k-entry inventory, 1e9 tickets, 1e12 jackpot pool) crashed
streak/buy paths or passed through unbounded into the surface
and persisted home. Fix caps consumables/tickets, refuses
at-cap and owned-title buys without charging, and sanitises
game state on every _game access.
"""
import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

def fresh(bal=10**9):
    me = {"wallet": {"balance": bal, "history": []}}
    return me, app._game(me)

def buy(me, what):
    return app._game_command(me, "buy " + what, "buy " + what)

class InventoryFix85(unittest.TestCase):
    def test_consumable_stack_capped_and_at_cap_buy_not_charged(self):
        me, g = fresh()
        for _ in range(60):
            buy(me, "streak freeze")
        held = g["inventory"].count("streak freeze")
        self.assertLessEqual(held, 20)
        bal = me["wallet"]["balance"]
        out, _ = buy(me, "streak freeze")
        self.assertEqual(me["wallet"]["balance"], bal)
        self.assertEqual(g["inventory"].count("streak freeze"), held)
        self.assertIn("cap", out.lower())

    def test_ticket_stack_capped_and_at_cap_buy_not_charged(self):
        me, g = fresh()
        for _ in range(80):
            buy(me, "jackpot ticket")
        self.assertLessEqual(g["tickets"], 50)
        bal = me["wallet"]["balance"]
        out, _ = buy(me, "jackpot ticket")
        self.assertEqual(me["wallet"]["balance"], bal)
        self.assertIn("cap", out.lower())

    def test_owned_title_rebuy_refused_not_charged(self):
        me, g = fresh(100000)
        buy(me, "title: Arcade Royalty")
        bal = me["wallet"]["balance"]
        out, _ = buy(me, "title: Arcade Royalty")
        self.assertEqual(me["wallet"]["balance"], bal)
        self.assertIn("already", out.lower())
        # A different title still buys fine.
        buy(me, "title: Minesweeper Legend")
        self.assertEqual(g["title"], "Minesweeper Legend")
        self.assertLess(me["wallet"]["balance"], bal)

    def test_corrupt_inventory_and_tickets_do_not_crash(self):
        me, g = fresh()
        g["inventory"] = "streak freeze"
        g["last_play"] = "2020-01-01"
        app._touch_streak(me, g)  # must not raise
        self.assertIsInstance(g["inventory"], list)
        me2, g2 = fresh()
        g2["tickets"] = "7"
        buy(me2, "jackpot ticket")  # must not raise
        self.assertIsInstance(g2["tickets"], int)

    def test_forged_huge_state_sanitised(self):
        me, g = fresh()
        g["inventory"] = ["streak freeze"] * 100000 + ["forged"] * 100000
        g["tickets"] = 10**9
        g["jackpot"] = 10**12
        surf = app._game_surface(me)
        self.assertLessEqual(len(surf["inventory"]), 40)
        self.assertNotIn("forged", surf["inventory"])
        self.assertLessEqual(g["tickets"], 50)
        self.assertLessEqual(g["jackpot"], 1000000)

    def test_legit_buy_draw_and_freeze_still_work(self):
        me, g = fresh(5000)
        buy(me, "streak freeze")
        buy(me, "jackpot ticket")
        self.assertEqual(g["inventory"].count("streak freeze"), 1)
        self.assertEqual(g["tickets"], 1)
        out, tool = app._game_command(me, "jackpot draw", "jackpot draw")
        self.assertEqual(tool, "game.jackpot_draw")
        self.assertEqual(g["tickets"], 0)

if __name__ == "__main__":
    unittest.main()
