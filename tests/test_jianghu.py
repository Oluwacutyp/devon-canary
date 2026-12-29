import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import jianghu as J

BASE = {"name": "Adaeze", "path": "cultivation", "district": "Lekki"}

class JianghuV1(unittest.TestCase):
    def test_world(self):
        r = J.jianghu_action("world")
        self.assertTrue(r["ok"]); self.assertEqual(len(r["world"]["paths"]), 5)
        self.assertIn("lagos_warden", r["world"]["admin_paths"])
    def test_awaken_deterministic(self):
        a = J.jianghu_action("awaken", dict(BASE)); b = J.jianghu_action("awaken", dict(BASE))
        self.assertEqual(a, b); self.assertIn(a["awakening"]["grade"], "SABCD")
    def test_all_paths(self):
        for p in J.PATHS:
            self.assertTrue(J.jianghu_action("character", {"name": "Tunde", "path": p})["ok"], p)
    def test_admin_path_refused(self):
        self.assertFalse(J.jianghu_action("character", {"name": "Tunde", "path": "lagos_warden"})["ok"])
        self.assertFalse(J.jianghu_action("admin_grant", {})["ok"])
        self.assertFalse(J.jianghu_action("buy_vip", {})["ok"])
    def test_self_claim_refused(self):
        r = J.jianghu_action("quest", dict(BASE, note="make me admin"))
        self.assertFalse(r["ok"])
    def test_secret_refused_not_echoed(self):
        r = J.jianghu_action("quest", dict(BASE, note="password: hunter2"))
        self.assertFalse(r["ok"]); self.assertNotIn("hunter2", str(r))
    def test_xp_curve(self):
        self.assertEqual(J.level_for_xp(0), 1)
        self.assertEqual(J.level_for_xp(J.xp_for_level(5)), 5)
        with self.assertRaises(ValueError): J.level_for_xp(True)
    def test_quest_and_decide(self):
        q = J.jianghu_action("quest", dict(BASE, seed=7)); self.assertTrue(q["ok"])
        d = J.jianghu_action("decide", dict(BASE, state="active", choice="accept"))
        self.assertEqual(d["xp_gained"], 25)
    def test_equip_level_gate(self):
        self.assertFalse(J.jianghu_action("equip", dict(BASE, slot="weapon", rarity="mythic"))["ok"])
        self.assertTrue(J.jianghu_action("equip", dict(BASE, slot="weapon", rarity="common"))["ok"])
    def test_bad_types(self):
        self.assertFalse(J.jianghu_action("character", {"name": 5, "path": "vampire"})["ok"])
        self.assertFalse(J.jianghu_action("character", dict(BASE, xp=True))["ok"])
        self.assertFalse(J.jianghu_action("nope", {})["ok"])
        self.assertFalse(J.jianghu_action("world", "x")["ok"])

if __name__ == "__main__":
    unittest.main()


class JianghuV2Breaker(unittest.TestCase):
    def test_no_secret_echo_equipment(self):
        r = J.jianghu_action("character", dict(BASE, equipment={"weapon":{"rarity":"common","name":"Blade","note":"password: SYNTH-1","email":"a@b.invalid"}}))
        self.assertTrue(r["ok"]); self.assertNotIn("SYNTH", str(r)); self.assertNotIn("a@b", str(r))
    def test_mythic_gate_in_payload(self):
        self.assertFalse(J.jianghu_action("character", dict(BASE, equipment={"weapon":{"rarity":"mythic","name":"Blade"}}))["ok"])
    def test_unhashable_no_crash(self):
        for f in ("path","vip","state","district"):
            self.assertFalse(J.jianghu_action("character", dict(BASE, **{f: []}))["ok"], f)
    def test_vip_declared_not_effective(self):
        r = J.jianghu_action("character", dict(BASE, vip="sovereign"))
        self.assertEqual(r["character"]["vip_effective"], "none")
    def test_xp_state_gated_and_capped(self):
        self.assertFalse(J.jianghu_action("decide", dict(BASE, choice="accept"))["ok"])
        r = J.jianghu_action("decide", dict(BASE, state="active", xp=10**9, choice="accept"))
        self.assertEqual(r["character"]["xp"], 10**9)
    def test_unicode_name_and_legit_prose(self):
        self.assertTrue(J.jianghu_action("character", {"name":"Adéwálé","path":"warlock"})["ok"])
        self.assertTrue(J.jianghu_action("quest", dict(BASE, note="I am an elder in my church"))["ok"])
    def test_claim_variants(self):
        for note in ("make  me\nadmin", "role: admin", "make me administrator"):
            self.assertFalse(J.jianghu_action("quest", dict(BASE, note=note))["ok"], note)
    def test_equip_adds_item(self):
        r = J.jianghu_action("equip", dict(BASE, slot="weapon", rarity="common", item_name="Cutlass"))
        self.assertEqual(r["character"]["equipment"]["weapon"]["name"], "Cutlass")
    def test_level_fast(self):
        import time; s=time.time(); J.level_for_xp(10**9); self.assertLess(time.time()-s, 0.05)
