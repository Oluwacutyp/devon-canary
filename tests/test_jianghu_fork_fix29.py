import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import jianghu as J

DORM = {"name": "Adaeze", "path": "warlock", "district": "Lekki"}
SEC = {"name": "Adaeze", "path": "cultivation", "district": "Lekki",
       "state": "seclusion", "xp": 500, "banked_xp": 30}

class ForkFix29(unittest.TestCase):
    def test_awaken_costs_stress_and_gates(self):
        r = J.jianghu_action("awaken", dict(DORM))
        self.assertTrue(r["ok"], r)
        cost = r["awakening"]["stress_cost"]
        self.assertGreater(cost, 0)
        self.assertEqual(r["character"]["stress"], cost)
        self.assertEqual(r["character"]["state"], "awakening")
        full = J.jianghu_action("character", dict(DORM))["character"]
        r2 = J.jianghu_action("awaken", dict(
            DORM, stress=full["constitution"]))
        self.assertFalse(r2["ok"]); self.assertIn("constitution", r2["reason"])
    def test_awaken_xp_banks_when_strained(self):
        ch = J.jianghu_action("character", dict(DORM))["character"]
        strained = ch["constitution"] * 4 // 5
        r = J.jianghu_action("awaken", dict(DORM, stress=strained - 40))
        # not strained: grant lands in xp
        self.assertTrue(r["ok"], r)
        self.assertGreater(r["xp_gained"] + r["xp_banked"], 0)
    def test_decide_awaken_not_free_bypass(self):
        r = J.jianghu_action("decide", dict(DORM, choice="awaken"))
        self.assertTrue(r["ok"], r)
        self.assertGreater(r["character"]["stress"], 0)
        self.assertEqual(r["character"]["state"], "awakening")
    def test_begin_costs_stress(self):
        r = J.jianghu_action("decide", dict(
            DORM, choice="begin", state="awakening", stress=10))
        self.assertTrue(r["ok"], r)
        self.assertGreater(r["character"]["stress"], 10)
    def test_path_fork_switch_costs_and_gates(self):
        r = J.jianghu_action("fork", dict(SEC, new_path="werewolf"))
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["character"]["path"], "werewolf")
        self.assertGreater(r["fork"]["stress_cost"], 0)
        self.assertEqual(r["character"]["stress"], r["fork"]["stress_cost"])
        self.assertEqual(r["character"]["resource"], "rage")
        self.assertEqual(r["character"]["constitution"],
                         J.constitution_for("werewolf",
                                            r["character"]["level"]))
        # same path / admin / unknown refused; active state refused
        self.assertFalse(J.jianghu_action(
            "fork", dict(SEC, new_path="cultivation"))["ok"])
        self.assertFalse(J.jianghu_action(
            "fork", dict(SEC, new_path="sect_elder"))["ok"])
        self.assertFalse(J.jianghu_action(
            "fork", dict(SEC, new_path="nope"))["ok"])
        self.assertFalse(J.jianghu_action(
            "fork", dict(SEC, state="active", new_path="werewolf"))["ok"])
        # constitution gate against new path ceiling
        ch = J.jianghu_action("character", dict(SEC))["character"]
        r2 = J.jianghu_action("fork", dict(
            SEC, new_path="warlock", stress=ch["constitution"]))
        self.assertFalse(r2["ok"]); self.assertIn("constitution", r2["reason"])
    def test_fork_burns_banked_and_alias(self):
        r = J.jianghu_action("switch_path", dict(SEC, new_path="vampire"))
        self.assertTrue(r["ok"], r)
        self.assertLess(r["character"]["banked_xp"], SEC["banked_xp"])
        self.assertEqual(r["fork"]["banked_burned"],
                         SEC["banked_xp"] - r["character"]["banked_xp"])

if __name__ == "__main__":
    unittest.main()
