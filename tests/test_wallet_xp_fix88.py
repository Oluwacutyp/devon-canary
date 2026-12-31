"""fix88: wallet/XP forged bounds.

Defects pinned: fix85 capped inventory/tickets/pool, but wallet
balance and XP passed forged/corrupt state unbounded into the
surface and persisted home: 10**30 balance / 10**12 XP shown
verbatim (level/bet-cap inflated), string balance/XP crashed
hub/wallet/buy paths, negative balance soft-locked every buy
and bet, 10**100 XP crashed _level (float overflow in sqrt),
and _wallet_add/_award_xp had no clamp. Fix sanitises wallet
and XP on every _game access (caps named, legit balances
unchanged, restart-safe via next save) and clamps awards.
"""
import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

WALLET_CAP = 10 ** 12
XP_CAP = 10 ** 9

def fresh(bal=2500, xp=0):
    me = {"wallet": {"balance": bal, "history": []}}
    g = app._game(me)
    g["xp"] = xp
    return me, g

class WalletXpFix88(unittest.TestCase):
    def test_forged_huge_wallet_and_xp_sanitised(self):
        me, g = fresh(10 ** 30, 10 ** 12)
        surf = app._game_surface(me)
        self.assertLessEqual(me["wallet"]["balance"], WALLET_CAP)
        self.assertLessEqual(surf["xp"], XP_CAP)
        self.assertLessEqual(surf["level"], 3163)
        self.assertLessEqual(surf["bet_cap"], 250 * 3163)

    def test_corrupt_wallet_and_xp_do_not_crash(self):
        for bal, xp in (("rich", "lots"), (True, None), (-5000, -99),
                        (12.9, 3.7), (None, [1])):
            me, g = fresh(bal, xp)
            out, _ = app._game_command(me, "wallet", "wallet")
            self.assertIn("Wallet", out)
            out, _ = app._game_command(me, "/game", "/game")
            self.assertIn("Devon Arcade", out)
            self.assertIsInstance(me["wallet"]["balance"], int)
            self.assertGreaterEqual(me["wallet"]["balance"], 0)
            self.assertIsInstance(g["xp"], int)
            self.assertGreaterEqual(g["xp"], 0)

    def test_huge_xp_level_no_overflow(self):
        me, g = fresh(2500, 10 ** 100)
        self.assertLessEqual(app._level(g), 3163)
        surf = app._game_surface(me)
        self.assertLessEqual(surf["xp"], XP_CAP)

    def test_wallet_add_and_award_xp_clamped(self):
        me, g = fresh(WALLET_CAP - 10, XP_CAP - 5)
        app._game(me)
        bal = app._wallet_add(me, 10 ** 9, "forged win")
        self.assertLessEqual(bal, WALLET_CAP)
        app._award_xp(me, g, 10 ** 9, "forged")
        self.assertLessEqual(g["xp"], XP_CAP)
        bal = app._wallet_add(me, -(10 ** 15), "forged loss")
        self.assertGreaterEqual(bal, 0)

    def test_forged_history_bounded(self):
        me, g = fresh()
        me["wallet"]["history"] = ["x" * 5000] * 100000
        app._game(me)
        hist = me["wallet"]["history"]
        self.assertLessEqual(len(hist), 50)
        self.assertTrue(all(isinstance(h, str) and len(h) <= 200
                            for h in hist))
        me["wallet"]["history"] = "not a list"
        app._game(me)
        self.assertIsInstance(me["wallet"]["history"], list)

    def test_legit_balance_xp_and_buy_unchanged(self):
        me, g = fresh(2500, 10000)
        app._game(me)
        self.assertEqual(me["wallet"]["balance"], 2500)
        self.assertEqual(g["xp"], 10000)
        self.assertEqual(app._level(g), 11)
        out, tool = app._game_command(me, "buy streak freeze",
                                      "buy streak freeze")
        self.assertEqual(tool, "game.buy")
        self.assertLess(me["wallet"]["balance"], 2500)
        app._award_xp(me, g, 20, "play")
        self.assertEqual(g["xp"], 10020)

if __name__ == "__main__":
    unittest.main()
