"""fix95: forged siblings sweep (Merlin hardest).

fix85/88/90/93 capped inventory/tickets/pool, wallet/XP,
streak/stats and quests/mines/guess, but siblings remained:
a forged/huge title equipped free and flooded hub/surface;
forged last/orb_last/mines_last blobs (huge trajectory/extra
keys) persisted whole and returned by the surface; unknown
keys in game/quests/earned_today/wallet persisted unbounded;
non-dict game crashed _game; corrupt/huge gallery rows
crashed gallery/variation and persisted unbounded. Pool
per-scope seed/reset verified legit. start_door addressee
check for grid-clear/first-run is pinned in nomorals-2.0.
"""
import json, os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

def fresh(bal=100000):
    me = {"wallet": {"balance": bal, "history": []}}
    return me, app._game(me)

class ForgedSiblingsFix95(unittest.TestCase):
    def test_forged_title_not_equipped_not_flooded(self):
        me, g = fresh()
        g["title"] = "Forged Emperor " + "x" * 5000
        surf = app._game_surface(me)
        self.assertEqual(surf["title"], "")
        self.assertLess(len(app._game_hub(me, g)), 5000)
        # legit shop title survives
        g["title"] = "Arcade Royalty"
        self.assertEqual(app._game_surface(me)["title"], "Arcade Royalty")

    def test_forged_last_orb_mines_last_bounded(self):
        me, g = fresh()
        g["last"] = {"kind": "slots", "bet": 10 ** 12, "won": 10 ** 12,
                     "blob": "x" * 100000, "spins": [["7️⃣"]] * 10000}
        g["orb_last"] = {"bet": 10 ** 12, "bin": 99, "mult": 10 ** 9,
                         "win": 10 ** 12, "trajectory": [[0, 0]] * 100000,
                         "hits": list(range(100000)), "aim": 999,
                         "blob": "y" * 100000}
        g["mines_last"] = {"bet": 100, "mines": 3, "picked": [1],
                           "bombs": [2, 3, 4], "win": 10 ** 12,
                           "outcome": "x" * 5000, "mult": "lots",
                           "blob": "z" * 100000}
        surf = app._game_surface(me)
        self.assertLess(len(json.dumps(surf)), 200000)
        self.assertNotIn("blob", g["last"])
        self.assertNotIn("blob", g["orb_last"])
        self.assertNotIn("blob", g["mines_last"])
        self.assertLessEqual(len(g["orb_last"]["trajectory"]), 900)
        self.assertLessEqual(g["last"]["bet"], 10 ** 9)

    def test_unknown_keys_dropped_everywhere(self):
        me, g = fresh()
        for i in range(10000):
            g["junk%d" % i] = "x" * 100
        g["quests"] = {"date": "2020-01-01", "claimed": [], "items": [],
                       "blob": "x" * 100000}
        g["earned_today"] = {"date": "2020-01-01", "guess_prize": 0,
                             "guess_xp": 0, "blob": "x" * 100000}
        me["wallet"]["blob"] = "x" * 100000
        app._game(me)
        self.assertLess(len(json.dumps(me)), 50000)
        self.assertFalse(any(k.startswith("junk") for k in g))

    def test_non_dict_game_and_gallery_no_crash(self):
        me = {"wallet": {"balance": 1000, "history": []}, "game": "running",
              "gallery": "junk"}
        g = app._game(me)  # must not raise
        self.assertIsInstance(g, dict)
        out, _ = app._game_command(me, "my gallery", "my gallery")
        self.assertIn("empty", out.lower())
        me["gallery"] = [42, None, {"prompt": "x" * 5000,
                                     "source": "y" * 5000,
                                     "data_uri": "data:x," + "z" * 5000000,
                                     "style": "anime", "blob": "q" * 100000}
                         ] + [{"prompt": "p%d" % i, "source": "s",
                               "data_uri": "data:x,1", "style": "auto"}
                              for i in range(10000)]
        app._game(me)
        self.assertLessEqual(len(me["gallery"]), 24)
        self.assertLess(len(json.dumps(me["gallery"])), 600000)
        out, _ = app._game_command(me, "my gallery", "my gallery")
        self.assertLess(len(out), 600000)

    def test_pool_seed_reset_legit_and_forged_capped(self):
        me, g = fresh()
        self.assertEqual(g["jackpot"], 10000)  # per-scope seed
        g["jackpot"] = 10 ** 12
        app._game(me)
        self.assertLessEqual(g["jackpot"], 1000000)
        g["jackpot"] = -500
        app._game(me)
        self.assertGreaterEqual(g["jackpot"], 0)

    def test_prior_forged_shapes_not_regressed(self):
        me, g = fresh()
        g["inventory"] = ["streak freeze"] * 1000
        g["tickets"] = 10 ** 9
        g["streak"] = 10 ** 12
        g["xp"] = 10 ** 12
        me["wallet"]["balance"] = 10 ** 30
        surf = app._game_surface(me)
        self.assertLessEqual(len(surf["inventory"]), 40)
        self.assertLessEqual(g["tickets"], 50)
        self.assertLessEqual(g["streak"], 3650)
        self.assertLessEqual(me["wallet"]["balance"], 10 ** 12)

    def test_legit_play_unchanged(self):
        me, g = fresh()
        out, _ = app._game_command(me, "buy title: Arcade Royalty",
                                   "buy title: Arcade Royalty")
        self.assertEqual(g["title"], "Arcade Royalty")
        out = app._slots(me, g, 100, 2)
        self.assertIn("spins", out)
        self.assertEqual(g["last"]["kind"], "slots")
        me["gallery"] = [{"id": "a", "t": "2026-01-01", "prompt": "cat",
                          "style": "anime", "size": "square",
                          "source": "local", "seed": 7,
                          "data_uri": "data:image/svg+xml;base64,AA"}]
        out, _ = app._game_command(me, "my gallery", "my gallery")
        self.assertIn("cat", out)

if __name__ == "__main__":
    unittest.main()
