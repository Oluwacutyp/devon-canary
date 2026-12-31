"""fix75: shop jackpot ticket draw honesty.

Defect pinned: shop sold a 🪙300 "jackpot ticket" promising
"enter tonight's jackpot draw", but no draw existed anywhere —
tickets only incremented, never consumed, pool only paid via
Slots 7x3. Fix wires a real draw: 1-in-10, prize 25% of pool
capped 🪙2,500 (EV 🪙250 < 🪙300 price, no farm), ticket
consumed exactly once, odds named at sale.
"""
import os, sys, tempfile, unittest
from unittest import mock
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

def fresh(bal=1000):
    me = {"wallet": {"balance": bal, "history": []}}
    return me, app._game(me)

class ShopTicketFix75(unittest.TestCase):
    def test_shop_names_odds_prize_and_draw_command_not_tonight(self):
        me, g = fresh()
        out, _ = app._game_command(me, "game shop", "game shop")
        self.assertIn("jackpot ticket", out)
        self.assertNotIn("tonight", out.lower())
        self.assertIn("1-in-10", out)
        self.assertIn("jackpot draw", out.lower())

    def test_buy_then_draw_consumes_ticket_once_lose(self):
        me, g = fresh(1000)
        out, _ = app._game_command(me, "buy jackpot ticket",
                                   "buy jackpot ticket")
        self.assertEqual(g["tickets"], 1)
        self.assertIn("jackpot draw", out.lower())
        self.assertEqual(me["wallet"]["balance"], 700)
        with mock.patch.object(app.random, "randrange", return_value=5):
            out, _ = app._game_command(me, "jackpot draw", "jackpot draw")
        self.assertEqual(g["tickets"], 0)
        self.assertEqual(me["wallet"]["balance"], 700)
        self.assertIn("no win", out.lower())
        # Same ticket cannot be drawn again.
        out, _ = app._game_command(me, "jackpot draw", "jackpot draw")
        self.assertEqual(g["tickets"], 0)
        self.assertEqual(me["wallet"]["balance"], 700)
        self.assertIn("no jackpot ticket", out.lower())

    def test_draw_win_pays_capped_pool_share_and_reduces_pool(self):
        me, g = fresh(700)
        g["tickets"] = 1
        g["jackpot"] = 100000  # forged/huge pool must not mint unbounded
        with mock.patch.object(app.random, "randrange", return_value=0):
            out, _ = app._game_command(me, "jackpot draw", "jackpot draw")
        self.assertEqual(g["tickets"], 0)
        self.assertEqual(me["wallet"]["balance"], 700 + 2500)
        self.assertEqual(g["jackpot"], 100000 - 2500)
        self.assertIn("2,500", out)

    def test_draw_without_ticket_refused_no_mint(self):
        me, g = fresh(500)
        pool = g["jackpot"]
        out, _ = app._game_command(me, "jackpot draw", "jackpot draw")
        self.assertEqual(me["wallet"]["balance"], 500)
        self.assertEqual(g["jackpot"], pool)
        self.assertIn("no jackpot ticket", out.lower())

    def test_expected_value_below_ticket_price_no_farm(self):
        price = next(p for n, p, d in app._GAME_SHOP
                     if n == "jackpot ticket")
        ev = app._F75_DRAW_MAX_PRIZE / app._F75_DRAW_ODDS
        self.assertLess(ev, price)

    def test_forged_negative_tickets_and_pool_do_not_mint(self):
        me, g = fresh(500)
        g["tickets"] = -3
        g["jackpot"] = -1000
        out, _ = app._game_command(me, "jackpot draw", "jackpot draw")
        self.assertEqual(me["wallet"]["balance"], 500)
        self.assertIn("no jackpot ticket", out.lower())

if __name__ == "__main__":
    unittest.main()
