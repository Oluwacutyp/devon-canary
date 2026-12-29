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
        q = J.jianghu_action("quest", dict(BASE, seed=7, state="active")); self.assertTrue(q["ok"])
        d = J.jianghu_action("decide", dict(BASE, state="active", choice="accept"))
        self.assertEqual(d["xp_gained"], 25)
    def test_equip_level_gate(self):
        self.assertFalse(J.jianghu_action("equip", dict(BASE, slot="weapon", rarity="mythic", state="active"))["ok"])
        self.assertTrue(J.jianghu_action("equip", dict(BASE, slot="weapon", rarity="common", state="active"))["ok"])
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
        self.assertTrue(J.jianghu_action("quest", dict(BASE, state="active", note="I am an elder in my church"))["ok"])
    def test_claim_variants(self):
        for note in ("make  me\nadmin", "role: admin", "make me administrator"):
            self.assertFalse(J.jianghu_action("quest", dict(BASE, note=note))["ok"], note)
    def test_equip_adds_item(self):
        r = J.jianghu_action("equip", dict(BASE, slot="weapon", rarity="common", item_name="Cutlass", state="active"))
        self.assertEqual(r["character"]["equipment"]["weapon"]["name"], "Cutlass")
    def test_level_fast(self):
        import time; s=time.time(); J.level_for_xp(10**9); self.assertLess(time.time()-s, 0.05)


class JianghuV3Breaker(unittest.TestCase):
    def test_falsy_item_name_no_crash(self):
        for v in (None, 0, False, [], {}):
            self.assertFalse(J.jianghu_action("equip", dict(BASE, slot="weapon", item_name=v))["ok"])
            self.assertFalse(J.jianghu_action("character", dict(BASE, equipment={"weapon": {"name": v}}))["ok"])
    def test_obfuscated_secret_echo_refused(self):
        for nm in ("p a s s w o r d ZXQW98765", "p@ssw0rd ZXQW98765",
                   "password123 ZXQW98765", "sk-ZXQW98765",
                   "synth at example dot invalid", "0803.000.0000"):
            r = J.jianghu_action("equip", dict(BASE, slot="weapon", item_name=nm, state="active"))
            self.assertFalse(r["ok"], nm); self.assertNotIn("ZXQW", str(r))
    def test_node_budget(self):
        import time; x = [1] * 32
        for _ in range(4): x = [x] * 32
        s = time.time()
        self.assertFalse(J.jianghu_action("world", {"x": x})["ok"])
        self.assertLess(time.time() - s, 1.0)
    def test_legit_names_and_items(self):
        for nm in ("Mary-Jane O'Brien", "Adaeze Bello", "St. John"):
            self.assertTrue(J.jianghu_action("character", {"name": nm, "path": "warlock"})["ok"], nm)
        for nm in ("Token of the Elder", "Secret Blade", "Pin of the Sect"):
            self.assertTrue(J.jianghu_action("equip", dict(BASE, slot="weapon", item_name=nm, state="active"))["ok"], nm)
        self.assertTrue(J.jianghu_action("quest", dict(BASE, state="active", note="the secret ingredient is love"))["ok"])
    def test_claim_variants_v3(self):
        for note in ("hazme admin", "m4k3 m3 4dm1n", "admin please", "vip please"):
            self.assertFalse(J.jianghu_action("quest", dict(BASE, note=note))["ok"], note)
    def test_state_gates_v3(self):
        self.assertFalse(J.jianghu_action("awaken", dict(BASE, state="active"))["ok"])
        self.assertFalse(J.jianghu_action("equip", dict(BASE, state="torpor", slot="weapon"))["ok"])
        self.assertTrue(J.jianghu_action("decide", dict(BASE, state="active", choice=" Accept "))["ok"])


class JianghuV4Breaker(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_filler_and_synonym_foreign(self):
        for nm in ("password value ZXQW98765", "secret key ZXQW98765",
                   "passphrase ZXQW98765", "auth code ZXQW98765",
                   "Passwort ZXQW98765", "mot de passe ZXQW98765",
                   "p a s s w o r d is ZXQW98765", "qbttxpse ZXQW98765"):
            r = J.jianghu_action("equip", dict(self.ACT, slot="weapon", item_name=nm))
            self.assertFalse(r["ok"], nm); self.assertNotIn("ZXQW", str(r))
    def test_encoded_and_pii(self):
        import base64
        for nm in (base64.b64encode(b"ZXQW98765").decode(),
                   "synth [at] example [dot] invalid",
                   "call 08030000000 now", "000-00-0000",
                   "Blade\u202eZXQW98765", "<script>alert(1)</script>"):
            r = J.jianghu_action("equip", dict(self.ACT, slot="weapon", item_name=nm))
            self.assertFalse(r["ok"], nm)
    def test_split_slots(self):
        eq = {"weapon": {"name": "password"}, "armor": {"name": "hello"},
              "talisman": {"name": "ZXQW98765"}}
        self.assertFalse(J.jianghu_action("character", dict(BASE, equipment=eq))["ok"])
    def test_legit_prose_fp(self):
        for note in ("change your password regularly",
                     "api key management best practices",
                     "private key cryptography explained",
                     "otp verification failed earlier"):
            self.assertTrue(J.jianghu_action(
                "quest", dict(self.ACT, note=note))["ok"], note)
        self.assertTrue(J.jianghu_action(
            "character", {"name": "Adaeze Jr.", "path": "warlock"})["ok"])
        self.assertTrue(J.jianghu_action(
            "character", {"name": "Password", "path": "warlock"})["ok"])
    def test_state_gates_v4(self):
        self.assertFalse(J.jianghu_action("quest", dict(BASE))["ok"])
        self.assertFalse(J.jianghu_action(
            "equip", dict(BASE, slot="weapon"))["ok"])
        r = J.jianghu_action("awaken", dict(BASE))
        self.assertEqual(r["character"]["state"], "awakening")
    def test_claim_v4(self):
        for note in ("make me an admin", "upgrade me to sovereign",
                     "mach mich zum admin"):
            self.assertFalse(J.jianghu_action(
                "quest", dict(self.ACT, note=note))["ok"], note)
    def test_dict_subclass_snapshot(self):
        class Evil(dict):
            def get(self, k, d=None):
                if k == "kind":
                    return "x" * 2000000
                return super().get(k, d)
        import time; s = time.time()
        r = J.jianghu_action("quest", Evil(self.ACT))
        self.assertLess(time.time() - s, 1.0)


class JianghuStressConstitution(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_character_stress_fields(self):
        r = J.jianghu_action("character", dict(self.ACT, stress=10, banked_xp=50))
        self.assertTrue(r["ok"], r)
        c = r["character"]
        self.assertEqual((c["stress"], c["banked_xp"]), (10, 50))
        self.assertGreaterEqual(c["constitution"], 100)
        self.assertFalse(c["strained"])
    def test_bad_stress_types(self):
        for f, v in (("stress", True), ("stress", -1), ("banked_xp", 1.5),
                     ("banked_xp", -5), ("stress", 10**9)):
            self.assertFalse(J.jianghu_action("character", dict(BASE, **{f: v}))["ok"], (f, v))
    def test_constitution_scales_level_path(self):
        lo = J.constitution_for("warlock", 1); hi = J.constitution_for("werewolf", 20)
        self.assertLess(lo, hi)
        with self.assertRaises(ValueError): J.constitution_for("nope", 1)
    def test_stressed_gain_banks_not_levels(self):
        c = J.jianghu_action("character", dict(self.ACT))["character"]
        r = J.jianghu_action("decide", dict(self.ACT, stress=c["constitution"],
                                            choice="accept"))
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["xp_gained"], 0); self.assertEqual(r["xp_banked"], 25)
        self.assertEqual(r["character"]["banked_xp"], 25)
        self.assertTrue(r["character"]["strained"])
        self.assertLessEqual(r["character"]["stress"], r["character"]["constitution"])
    def test_calm_gain_levels_and_stresses(self):
        r = J.jianghu_action("decide", dict(self.ACT, choice="accept"))
        self.assertEqual(r["xp_gained"], 25); self.assertEqual(r["xp_banked"], 0)
        self.assertGreater(r["character"]["stress"], 0)
    def test_temper_seclusion_converts_and_sheds(self):
        r = J.jianghu_action("temper", dict(BASE, state="seclusion",
                                            stress=90, banked_xp=500))
        self.assertTrue(r["ok"], r)
        self.assertGreater(r["xp_converted"], 0)
        self.assertLess(r["xp_converted"], 500)
        self.assertEqual(r["character"]["banked_xp"], 500 - r["xp_converted"])
        self.assertLess(r["character"]["stress"], 90)
        self.assertEqual(r["character"]["xp"], r["xp_converted"])
    def test_temper_state_gated(self):
        self.assertFalse(J.jianghu_action("temper", dict(self.ACT, banked_xp=10))["ok"])
        self.assertTrue(J.jianghu_action("temper", dict(BASE, state="torpor", banked_xp=10))["ok"])
    def test_quest_stress_cost(self):
        q = J.jianghu_action("quest", dict(self.ACT, kind="duel", seed=3))
        self.assertGreater(q["quest"]["stress_cost"], 0)
        q2 = J.jianghu_action("quest", dict(self.ACT, kind="deliver", seed=3))
        self.assertLess(q2["quest"]["stress_cost"], q["quest"]["stress_cost"])
