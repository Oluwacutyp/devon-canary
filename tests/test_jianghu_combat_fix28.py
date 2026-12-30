import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import jianghu as J

ACT = {"name": "Adaeze", "path": "cultivation", "district": "Lekki",
       "state": "active"}

class CombatFix28(unittest.TestCase):
    def test_equip_stress_cost_and_gate(self):
        r = J.jianghu_action("equip", dict(ACT, slot="weapon",
                             rarity="uncommon", item_name="Cutlass",
                             xp=J.xp_for_level(9)))
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["equipped"]["stress_cost"], 3)
        self.assertEqual(r["character"]["stress"], 3)
        # constitution gate: no room for the cost -> refused, rest first
        full = J.jianghu_action("character", dict(ACT))["character"]
        r2 = J.jianghu_action("equip", dict(
            ACT, slot="weapon", rarity="common", item_name="Cutlass",
            stress=full["constitution"]))
        self.assertFalse(r2["ok"]); self.assertIn("constitution", r2["reason"])
    def test_unequip(self):
        eq = {"weapon": {"name": "Cutlass", "rarity": "common"}}
        r = J.jianghu_action("unequip", dict(ACT, slot="weapon",
                             equipment=eq))
        self.assertTrue(r["ok"], r)
        self.assertNotIn("weapon", r["character"]["equipment"])
        self.assertFalse(J.jianghu_action(
            "unequip", dict(ACT, slot="weapon"))["ok"])
    def test_combat_duel_stress_and_power(self):
        eq = {"weapon": {"name": "Cutlass", "rarity": "common"},
              "armor": {"name": "Vest", "rarity": "common"}}
        r = J.jianghu_action("combat", dict(ACT, equipment=eq,
                             opponent_level=1, seed=7))
        self.assertTrue(r["ok"], r)
        self.assertIn(r["combat"]["outcome"], ("win", "loss"))
        self.assertEqual(r["combat"]["stress_cost"], 24)
        self.assertEqual(r["character"]["stress"], 24)
        self.assertGreater(r["character"]["combat_power"], 0)
        # armor rarity shaves duel stress, floor applies
        r2 = J.jianghu_action("combat", dict(
            ACT, xp=J.xp_for_level(25), opponent_level=1, seed=7,
            equipment={"armor": {"name": "Plate", "rarity": "epic"}}))
        self.assertTrue(r2["ok"], r2)
        self.assertEqual(r2["combat"]["stress_cost"], 18)
    def test_combat_constitution_gate_and_strained_bank(self):
        full = J.jianghu_action("character", dict(ACT))["character"]
        r = J.jianghu_action("combat", dict(
            ACT, opponent_level=1, stress=full["constitution"] - 10))
        self.assertFalse(r["ok"]); self.assertIn("constitution", r["reason"])
        strained = dict(ACT, stress=full["constitution"] * 4 // 5)
        # strained but room for cost: gain banks, xp unchanged
        r2 = J.jianghu_action("combat", dict(strained, opponent_level=1,
                              seed=3))
        if r2["ok"]:
            self.assertEqual(r2["character"]["xp"], 0)
            self.assertGreater(r2["xp_banked"], 0)
    def test_combat_validation(self):
        for bad in ({"opponent_level": 0}, {"opponent_level": True},
                    {"opponent_level": "3"}, {"seed": 10 ** 7}):
            self.assertFalse(J.jianghu_action(
                "combat", dict(ACT, **bad))["ok"], bad)
        self.assertFalse(J.jianghu_action(
            "combat", dict(ACT, state="torpor"))["ok"])
    def test_decide_kind_stress(self):
        d = J.jianghu_action("decide", dict(ACT, choice="accept",
                             kind="duel"))
        self.assertTrue(d["ok"], d)
        self.assertEqual(d["character"]["stress"], 24)
        self.assertFalse(J.jianghu_action(
            "decide", dict(ACT, choice="accept", kind="nope"))["ok"])

if __name__ == "__main__":
    unittest.main()
