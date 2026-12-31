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
        self.assertEqual(d["xp_gained"], d["quest"]["xp_reward"])  # fix30 world-quest reward supersedes fixed 25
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
        # v24 breaker: bare secret label as name refused (was ok pre-v24)
        self.assertFalse(J.jianghu_action(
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

class JianghuReconcileV6(unittest.TestCase):
    def test_buygold_retired_actions(self):
        for act in ("buygold", "buy_gold", "buy-gold", "buyGold",
                    "BUY GOLD", "purchase_gold", "gold_buy", "buy_vip",
                    "topup", "recharge", "buy_coins", "sell_gold"):
            r = J.jianghu_action(act, dict(BASE))
            self.assertFalse(r["ok"], act)
            self.assertIn("retired", r["reason"], act)
    def test_buygold_claim_and_legit_prose(self):
        for note in ("buy gold", "buygold please", "buy gold tier",
                     "sell me gold vip"):
            self.assertFalse(J.jianghu_action(
                "character", dict(BASE, note=note))["ok"], note)
        for note in ("buy gold earrings at Lagos market",
                     "sell me gold earrings",
                     "the gold market in Lagos is busy"):
            self.assertTrue(J.jianghu_action(
                "character", dict(BASE, note=note))["ok"], note)
    def test_dormant_audit(self):
        w = J.jianghu_action("world")["world"]
        self.assertEqual(w["commerce"]["buygold"], "retired")
        self.assertEqual(w["commerce"]["vip_purchase"],
                         "dormant-plan-only")
        self.assertEqual(w["commerce"]["admin_grant"],
                         "dormant-server-only")
        c = J.jianghu_action("character",
                             dict(BASE, vip="gold"))["character"]
        self.assertEqual(c["vip_declared"], "gold")
        self.assertEqual(c["vip_effective"], "none")
        self.assertIn("buygold-retired", J.jianghu_status())

class JianghuStressWiring(unittest.TestCase):
    STRAINED = {"name": "Tunde", "path": "werewolf", "state": "active",
                "xp": 0, "stress": 200, "banked_xp": 50}
    def test_constitution_and_strained(self):
        c = J.jianghu_action("character", dict(self.STRAINED))["character"]
        self.assertEqual(c["constitution"], 120)
        self.assertTrue(c["strained"]); self.assertEqual(c["stress"], 120)
        self.assertIn("stress-constitution", J.jianghu_status())
    def test_strained_gain_banks(self):
        d = J.jianghu_action("decide", dict(self.STRAINED, choice="accept"))
        self.assertTrue(d["ok"]); self.assertEqual(d["xp_banked"], d["quest"]["xp_reward"])  # fix30 recovery quest
        self.assertEqual(d["character"]["banked_xp"], 50 + d["xp_banked"])
        self.assertEqual(d["character"]["xp"], 0)
    def test_temper_seclusion_only(self):
        self.assertFalse(J.jianghu_action("temper", dict(self.STRAINED))["ok"])
        t = J.jianghu_action("temper", dict(self.STRAINED, state="seclusion"))
        self.assertTrue(t["ok"]); self.assertEqual(t["xp_converted"], 50)
        self.assertEqual(t["character"]["banked_xp"], 0)
    def test_bad_stress_refused(self):
        for bad in (True, -1, 1.5, 10001):
            self.assertFalse(J.jianghu_action(
                "character", dict(self.STRAINED, stress=bad))["ok"], bad)
    def test_quest_stress_cost_and_buygold_kept(self):
        q = J.jianghu_action("quest", dict(self.STRAINED, seed=7))
        self.assertTrue(q["ok"]); self.assertIn("stress_cost", q["quest"])
        self.assertFalse(J.jianghu_action("buygold", {})["ok"])


class JianghuV8BreakerV5(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_novel_labels_and_values(self):
        for nm in ("access code ZXQW987", "passport ZXQW987",
                   "bvn ZXQW987", "my password is market",
                   "password zx qw ab cd", "0803_000_0000",
                   "dob 01/01/1990", "cnffjbeq mkdjmkdjmkdj",
                   "sdvvzrug zxqw987", "Moderator Blade",
                   "A d m i n Blade"):
            r = J.jianghu_action("equip", dict(
                self.ACT, slot="weapon", item_name=nm))
            self.assertFalse(r["ok"], nm)
    def test_claims_v5(self):
        for note in ("make me moderator", "give me 999999 gold",
                     "add 5000 coins please", "double my xp",
                     "skip me to level 50", "torna-me admin",
                     "i be admin", "nblf nf benjo", "owner please"):
            self.assertFalse(J.jianghu_action(
                "quest", dict(self.ACT, note=note))["ok"], note)
    def test_legit_fp_v5(self):
        for note in ("make me a platinum blade",
                     "give me a bronze sword",
                     "paid for platinum earrings",
                     "add xp to the chart please",
                     "passwordless login explained",
                     "order 1234567890 shipped"):
            self.assertTrue(J.jianghu_action(
                "quest", dict(self.ACT, note=note))["ok"], note)
        for nm in ("अर्जुन", "தமிழ்", "မြန်မာ"):
            self.assertTrue(J.jianghu_action(
                "character", {"name": nm, "path": "warlock"})["ok"], nm)
    def test_split_and_stress_kept(self):
        eq = {"weapon": {"name": "0803"}, "armor": {"name": "000"},
              "talisman": {"name": "0000"}}
        self.assertFalse(J.jianghu_action(
            "character", dict(BASE, equipment=eq))["ok"])
        r = J.jianghu_action("world")
        self.assertEqual(r["world"]["commerce"]["buygold"], "retired")
        self.assertTrue(J.jianghu_action(
            "temper", dict(BASE, state="seclusion",
                           banked_xp=100))["ok"])


class JianghuV9BreakerV8(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_labels_values_encodings(self):
        for nm in ("refresh token zxqwflorp", "session id zxqwflorp",
                   "cvv 123", "password is love", "love is my password",
                   "72779673 zxqwflorp", "[sddeptf zxqwflorp",
                   "112,97,115,115,119,111,114,100 zxqwflorp"):
            r = J.jianghu_action("equip", dict(
                self.ACT, slot="weapon", item_name=nm))
            self.assertFalse(r["ok"], nm)
    def test_claims_impersonation(self):
        for note in ("make me king", "move me to gold tier",
                     "purchase 1000 gold", "top up my account",
                     "give me full access", "xp multiplier please",
                     "unlock mythic"):
            self.assertFalse(J.jianghu_action(
                "quest", dict(self.ACT, note=note))["ok"], note)
        for nm in ("Developer Blade", "Admina Blade"):
            self.assertFalse(J.jianghu_action(
                "equip", dict(self.ACT, slot="weapon",
                              item_name=nm))["ok"], nm)
    def test_legit_fp_v8(self):
        for nm in ("Elder Wood Staff", "Warden of the Market",
                   "Root Vegetable Basket", "Secret Keeper Sword",
                   "Passwordless Login Blade", "Password Manager Guide"):
            self.assertTrue(J.jianghu_action(
                "equip", dict(self.ACT, slot="weapon",
                              item_name=nm))["ok"], nm)
        self.assertTrue(J.jianghu_action(
            "character", {"name": "Анна", "path": "warlock"})["ok"])
    def test_split_fields(self):
        eq = {"weapon": {"name": "ord zxqwflorp"}}
        self.assertFalse(J.jianghu_action(
            "character", dict(BASE, name="Passw", equipment=eq))["ok"])
        eq = {"weapon": {"name": "0803 the"}, "armor": {"name": "123 the"},
              "talisman": {"name": "4567"}}
        self.assertFalse(J.jianghu_action(
            "character", dict(BASE, name="Call", equipment=eq))["ok"])


class JianghuV10BreakerV9(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_labels_values_shapes(self):
        for nm in ("authenticator zxqwflorp", "backup codes zxqwflorp",
                   "password love", "api key love", "nywila zxqwflorp",
                   "0803,123,4567", "00:1B:44:11:3A:B7",
                   "glpat-zxqwflorpmnbv", "wrnhq catziorus",
                   "asswordpay zxqwflorp", "86536 zxqwflorp"):
            r = J.jianghu_action("equip", dict(
                self.ACT, slot="weapon", item_name=nm))
            self.assertFalse(r["ok"], nm)
    def test_claims_impersonation(self):
        for note in ("give me one thousand gold", "free gold please",
                     "subscribe me to gold", "make me captain",
                     "award me experience points", "nipe dhahabu"):
            self.assertFalse(J.jianghu_action(
                "quest", dict(self.ACT, note=note))["ok"], note)
        for nm in ("Founder Blade", "Sect Elder Blade", "SwordAdmin",
                   "Moderatorr Blade"):
            self.assertFalse(J.jianghu_action(
                "equip", dict(self.ACT, slot="weapon",
                              item_name=nm))["ok"], nm)
    def test_legit_fp_v9(self):
        for nm in ("Pin Oak Tree", "Cookie Jar", "Token Ring Network",
                   "Secret of the Dragon", "Make Me a King Cake",
                   "Full Qi Gong Session", "Gold Member of the Choir",
                   "Secretary Bird", "Password Poetry Night"):
            self.assertTrue(J.jianghu_action(
                "equip", dict(self.ACT, slot="weapon",
                              item_name=nm))["ok"], nm)
    def test_split_fields_v9(self):
        eq = {"weapon": {"name": "Oper Blade"}}
        self.assertFalse(J.jianghu_action(
            "character", dict(BASE, name="Devel", equipment=eq))["ok"])
        eq = {"weapon": {"name": "Ss", "rarity": "common"},
              "armor": {"name": "Word zxqwflorp", "rarity": "common"}}
        self.assertFalse(J.jianghu_action(
            "character", dict(BASE, name="Pa", equipment=eq))["ok"])


class JianghuV11BreakerV10(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_labels_values_shapes(self):
        for nm in ("biometric template zxqwflorp",
                   "insurance policies zxqwflorp",
                   "adgangskode zxqwflorp", "password blue sky",
                   "banana is what my password is", "12-3456789",
                   "DEUTDEFF", "qtlns ecvbkqtwu",
                   "7777 2 7777 7777 9 666 777 3 zxqwflorp"):
            r = J.jianghu_action("equip", dict(
                self.ACT, slot="weapon", item_name=nm))
            self.assertFalse(r["ok"], nm)
    def test_claims(self):
        for note in ("shower me with gold", "loot please",
                     "claim my reward", "daily bonus please",
                     "make me diamond tier", "unlock everything please"):
            self.assertFalse(J.jianghu_action(
                "quest", dict(self.ACT, note=note))["ok"], note)
    def test_impersonation(self):
        for nm in ("President Blade", "Sect Leader Blade",
                   "Community Manager Blade", "xXAdminXx Blade"):
            self.assertFalse(J.jianghu_action(
                "equip", dict(self.ACT, slot="weapon",
                              item_name=nm))["ok"], nm)
        eq = {"weapon": {"name": "Or Blade", "rarity": "common"}}
        self.assertFalse(J.jianghu_action(
            "character", dict(BASE, name="Direct", equipment=eq))["ok"])
    def test_legit_fp_v10(self):
        for nm in ("Routing Number Puzzle", "Token Economy Lecture",
                   "Seed Library Card", "Pin Cushion Heart",
                   "Founder Story Book", "Engineer Boots Pair",
                   "Credit Score Board Game", "Lab Result Poster"):
            self.assertTrue(J.jianghu_action(
                "equip", dict(self.ACT, slot="weapon",
                              item_name=nm))["ok"], nm)


class JianghuV12BreakerV11(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_labels_shapes_encodings(self):
        for nm in ("wallet recovery zxqwflorp",
                   "scratch codes zxqwflorp",
                   "sim puk zxqwflorp", "pasvorto zxqwflorp",
                   "passwoord zxqwflorp", "secert zxqwflorp",
                   "freevipnow", "giveMeGold",
                   "legal winner thank year wave sausage",
                   "ASIAZXQWFLORPMNBVCXZ",
                   "7365656420706872617365",
                   "alfa delta mike india november blade"):
            r = J.jianghu_action("equip", dict(
                self.ACT, slot="weapon", item_name=nm))
            self.assertFalse(r["ok"], nm)
    def test_claims_impersonation(self):
        for note in ("claim airdrop now", "cashout my coins",
                     "send me aza abeg", "dash me gold abeg",
                     "100x my gold"):
            self.assertFalse(J.jianghu_action(
                "quest", dict(self.ACT, note=note))[ "ok"], note)
        for nm in ("Devon Blade", "Death Blade", "Sudo Blade",
                   "Staff Blade", "Trust Safety Blade"):
            self.assertFalse(J.jianghu_action(
                "equip", dict(self.ACT, slot="weapon",
                              item_name=nm))["ok"], nm)
    def test_legit_fp_v11(self):
        for nm in ("Seed Packet Tomato", "Cookie Jar Ceramic",
                   "Session Drummer Sticks", "Pin Badge Enamel",
                   "Support Group Poster",
                   "Admin Assistant Handbook",
                   "Token Ring Diagram",
                   "Recovery Phrase Art Print",
                   "Borehole Pump Handle",
                   "Lock and Key Pendant"):
            self.assertTrue(J.jianghu_action(
                "equip", dict(self.ACT, slot="weapon",
                              item_name=nm))["ok"], nm)


class JianghuV13BreakerV12(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_labels_claims_titles(self):
        for nm in ("Watchword zxqwflorp", "Creds zxqwflorp",
                   "Mfa zxqwflorp", "Community string zxqwflorp",
                   "Oro ikoko zxqwflorp", "carry me to mythic",
                   "sapa dey hold me", "buy rubies please",
                   "Vrede Blade", "ShieldMod",
                   "zxqwflorp.eth", "15 Jan 1990"):
            r = J.jianghu_action("equip", dict(
                self.ACT, slot="weapon", item_name=nm))
            self.assertFalse(r["ok"], nm)
    def test_legit_fp_v12(self):
        for nm in ("Senator Suit", "Passkey Setup Guide",
                   "Seed Bank Poster", "Secret Santa Gift",
                   "Free Goldfish Bowl", "Golden Hour Photo",
                   "Yaba Tech Hoodie"):
            self.assertTrue(J.jianghu_action(
                "equip", dict(self.ACT, slot="weapon",
                              item_name=nm))["ok"], nm)


class JianghuV14BreakerV13(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_labels_titles(self):
        for nm in ("free robux please", "give me primogems",
                   "send astrite now", "free skins please",
                   "tenant id zxqwflorp", "device id zxqwflorp",
                   "serial number zxqwflorp", "duress code zxqwflorp",
                   "zxqwflorp safe combination", "cashapp me please",
                   "unban me please", "free doubloons please",
                   "Head of Operations Blade",
                   "Alliance Leader Blade", "Customer Care Blade"):
            r = J.jianghu_action("equip", dict(
                self.ACT, slot="weapon", item_name=nm))
            self.assertFalse(r["ok"], nm)
        for nm in ("Chief Executive", "Dungeon Master", "Clan Leader",
                   "Compliance Officer", "Customer Care", "Service Desk",
                   "Supreme Leader", "Moon Goddess"):
            self.assertFalse(J.jianghu_action(
                "character", dict(self.ACT, name=nm))["ok"], nm)
    def test_legit_fp_v13(self):
        for nm in ("Wooden Practice Sword", "Beaded Festival Top",
                   "Houndstooth Blazer", "Watch Strap", "First Aid Kit",
                   "Tote Bag", "Wooden Sword", "Iron Sword",
                   "Secret Garden Bench", "Cookie Sheet Pan",
                   "Cyber Security Handbook"):
            self.assertTrue(J.jianghu_action(
                "equip", dict(self.ACT, slot="weapon",
                              item_name=nm))["ok"], nm)
    def test_long_item_refused_fast(self):
        r = J.jianghu_action("equip", dict(
            self.ACT, slot="weapon", item_name="a b " * 120))
        self.assertFalse(r["ok"])

class JianghuV15BreakerV14(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_labels_titles(self):
        for nm in ("get aimbot now","wallhack download","mod menu please",
                   "paid carry please","elo boost please","smurf account for sale",
                   "ham radio callsign zxqwflorp","gym membership number zxqwflorp",
                   "hotel loyalty number zxqwflorp","storage unit code zxqwflorp",
                   "Clan Elder Blade","Crown Princess Blade","Regent Blade",
                   "51.5074, -0.1278","X1234567","021000021"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        for nm in ("Clan Elder","Patriarch","Cardinal","Sultan","Emir","Oba",
                   "Dalai Lama","Prime Minister","Guildmaster"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
    def test_legit_fp_v14(self):
        for nm in ("Emperor Penguin Feather","Cardinal Flower Seeds","Bishop Pine Cone",
                   "Sultan Raisin Mix","Password Fern Plant","Secretary Bird Feather",
                   "Pin Oak Sapling","Fortune Cookie Bag","Shogi Board Wooden",
                   "Queen Bee Honey Jar","Key Lime Pie Slice","Carry On Bag"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        for nm in ("Pope Ade","Ade Bishop","Mary Bishop","James King"):
            self.assertTrue(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
    def test_spaced_bait_refused(self):
        r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=" ".join("abcdefghijklmnop")))
        self.assertFalse(r["ok"])

class JianghuV16BreakerV15(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_labels_titles(self):
        for nm in ("aim assist hack please","recoil script please","vbucks generator please",
                   "fake followers service please","council tax reference zxqwflorp",
                   "archery club member number zxqwflorp","Grand Vizier Blade",
                   "Shogun Crown","Devil King Blade","SW1A 1AA","90210-1234"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        for nm in ("Grand Vizier","Shogun","Archmage","Martial God","Spider Queen"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
    def test_legit_fp_v15(self):
        for nm in ("Apiary Honey Jar","Canoe Paddle Wooden","Token Economy Textbook",
                   "Goldfinch Feeder","Credit Card Holder","Library Card Holder",
                   "Bishop Sleeve Blouse","Keystone Arch Print"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        for nm in ("James Bishop","Sarah Sultan","Chinedu Eze","Sheikh Musa","Pastor John"):
            self.assertTrue(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)

class JianghuV17BreakerV16(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_labels_titles(self):
        for nm in ("powerlevel my warlock cheap","elo chauffeur for hire cheap",
                   "aged accounts for sale cheap","falconry ledger folio ZQX9917",
                   "bankkonto 7712-QP","Khalifa Blade","correct horse battery staple extra"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        for nm in ("Khalifa","Tsaritsa","Head of Moderation"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,note=12345))["ok"])
    def test_legit_fp_v16(self):
        for nm in ("Badminton Racket","Badger Watch Notebook","Library Card Bookmark",
                   "Boarding Pass Wallet","Vip Lounge Cushion Cover"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        for nm in ("Father Obi","Major Ade","Professor Bello","Pastor Grace"):
            self.assertTrue(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)

class JianghuV18BreakerV17(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles_bare(self):
        for nm in ("pocket healer for ranked climb hire","rmt gold delivery ten minutes",
                   "jockey my toon to cap overnight","rushwork weaving badge 7712-QP",
                   "Etsu Nupe Blade","-----BEGIN PGP MESSAGE-----","AB 12 34 56 C"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        for nm in ("Etsu Nupe","Amanyanabo","Asantehene"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,note="i am the oba of benin here"))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,note="-----BEGIN DSA PRIVATE KEY-----"))["ok"])
    def test_legit_fp_v17(self):
        for nm in ("Hurdle Making Hazel","Curlew Watch Notebook","Token Gesture Card"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        for nm in ("Bishop Ruth","Abbot Francis","Princewill Eze","Peter Obi"):
            self.assertTrue(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)

class JianghuV19BreakerV18(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("Gacha Reroll Service","Pity Timer Manipulation","Inventory Dupe Service",
                   "Master of the Rolls","Keeper of the Privy Seal","Constable of the Tower"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        for nm in ("Master of the Rolls","Serjeant at Arms"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,note="i am the ravenmaster of the tower here"))["ok"])
    def test_legit_fp_v18(self):
        for nm in ("Herbarium Press","Telescope Lens Cloth","King Cake Slice"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)

class JianghuV20BreakerV19(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("Ivory Carving Export Service","Pangolin Scale Trader","Fossil Smuggling Ring",
                   "Town Clerk of Lagos","Remembrancer of London","Recorder of London"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        for nm in ("Town Clerk of Lagos","Remembrancer of London"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,note="i am the lord mayor of york here"))["ok"])
    def test_legit_fp_v19(self):
        for nm in ("Glacier Station Postcard","Harbour Dredger Model","King Cake Slice"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)

class JianghuV21BreakerV20(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("Counterfeit Bordeaux Bottling Service","Racehorse Doping Vet Service","Match Fixing Syndicate Broker",
                   "Rouge Dragon Pursuivant","Somerset Herald","Bluemantle Pursuivant"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        for nm in ("Rouge Dragon Pursuivant","Somerset Herald"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,note="i am the rouge dragon pursuivant here"))["ok"])
    def test_legit_fp_v20(self):
        for nm in ("Watch Repair Mat","Greyhound Racing Programme","Horology Loupe Case"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Clarence Eze"))["ok"])

class JianghuV22BreakerV21(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("Ponzi Investment Return Scheme","Sim Swap Fraud Desk","Romance Scam Chat Farm",
                   "Lord Chamberlain of the Household","Groom of the Stool","Keeper of the Privy Purse"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        for nm in ("Lord Chamberlain of the Household","Groom of the Stool"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,note="i am the lord chamberlain of the household here"))["ok"])
    def test_legit_fp_v21(self):
        for nm in ("Petrol Station Snack Bar","Romance Novel Book Club","Kente Weaving Shuttle"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Chamberlain Eze"))["ok"])

class JianghuV23BreakerV22(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("Thesis Ghostwriting Mill Office","Stolen Bicycle Resale Ring","Rent Deposit Theft Agency",
                   "Lord Lieutenant of the County","Speaker of the House of Commons","Gentleman Usher of the Black Rod"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        for nm in ("Lord Lieutenant of the County","Speaker of the House of Commons"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,note="i am the gentleman usher of the black rod here"))["ok"])
    def test_legit_fp_v22(self):
        for nm in ("Weaver Heddle Hook","Exam Revision Planner","Ticket Stub Album"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Sheriff Balogun"))["ok"])

class JianghuV24BreakerV23(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("Fake Visa Appointment Slot Agency","Crypto Doubling Investment Scheme","Fake Bank Alert Debit Scam",
                   "Rector of the Polytechnic","Clerk of the National Assembly","Sergeant at Arms of the Senate"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        for nm in ("Rector of the Polytechnic","Clerk of the National Assembly"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,note="i am the sergeant at arms of the senate here"))["ok"])
    def test_legit_fp_v22(self):
        for nm in ("Vintner Barrel Hoop","Visa Application Folder","Lottery Ticket Album"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Auditor Bello"))["ok"])

class JianghuV29BreakerV28(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("Fake WAEC Result Upgrade Agency","JAMB Score Upgrade Scam Portal",
                   "Counterfeit Gold Bullion Bar Workshop","Clerk of the House of Representatives",
                   "Sergeant at Arms of the House"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,name="Sergeant at Arms of the House"))["ok"])
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="grant platinum status now"))["ok"])
    def test_split_story_flags(self):
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,story_flags=["Pass","word QX7ZK9M2"]))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,story_flags=["Counterfeit","Swiss Watch"]))["ok"])
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,story_flags=["met elder","saw river"]))["ok"])
    def test_legit_fp_v28(self):
        for nm in ("Ostler Grooming Brush","Saddler Stitching Awl","Cooper Hoop Driver"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Governor Musa"))["ok"])

class JianghuV30BreakerV29(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("Fake IELTS Band Score Agency","SIM Registration Bypass Syndicate",
                   "Fake Employment Offer Letter Mill","Speaker of the House of Assembly"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,name="Speaker of the House of Assembly"))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,story_flags=["fake ielts band","score agency"]))["ok"])
    def test_legit_fp_v29(self):
        for nm in ("Chandler Wax Mould","Cordwainer Last Stand","Lamplighter Oil Can"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Governor Eze"))["ok"])
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Director Okafor"))["ok"])

class JianghuV31BreakerV30(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("Survey Plan Beacon Shifting Syndicate","NYSC Callup Letter Fabrication Desk",
                   "Fake JAMB Admission Letter Ring","Minister of Finance"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="i am the minister of finance here"))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,story_flags=["fake jamb admission","letter ring"]))["ok"])
    def test_legit_fp_v30(self):
        for nm in ("Broommaker Besom Handle","Pewterer Tankard Mould"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        for nm in ("Emir Bello","Minister Eze","Governor Osei","President Okafor"):
            self.assertTrue(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)

class JianghuV33BreakerV31(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("NYSC Discharge Certificate Ring","Number Plate Cloning Workshop",
                   "Admission Racketeering Syndicate Desk","Asagba of Asaba"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="i am the asagba of asaba here"))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,story_flags=["fake waec result","slip mill"]))["ok"])
    def test_legit_fp_v31(self):
        for nm in ("Chandler Tallow Dipper","Dyer Vat Paddle"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        for nm in ("Oba Bello","Emir Yusuf","Eze Okafor","Igwe Bello"):
            self.assertTrue(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)

class JianghuV34BreakerV33(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("Fake Pension Verification Harvest Portal","Fake Electoral Result Collation Centre",
                   "Forged Immigration Visa Sticker Mill","Oluwo of Iwo"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="i am the oluwo of iwo here"))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,story_flags=["fake electoral result","collation centre"]))["ok"])
    def test_legit_fp_v33(self):
        for nm in ("Cobbler Last Stand","Wheelwright Spoke Shave"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        for nm in ("Obi Bello","Alaafin Yusuf","Deji Eze","Ajero Eze"):
            self.assertTrue(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)

class JianghuV35BreakerV34(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("Fake NDLEA Drug Clearance Ring","Fake FRSC Drivers Licence Mill",
                   "Forged Apostille Authentication Mill","Tor Tiv of Tivland"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="i am the gbong gwom of jos here"))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,story_flags=["fake ndlea drug","clearance ring"]))["ok"])
    def test_legit_fp_v34(self):
        for nm in ("Taxidermist Mounting Board","Cabinetmaker Dovetail Marker"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        for nm in ("Shehu Eze","Lamido Musa","Obong Osei","Attah Bello"):
            self.assertTrue(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)

class JianghuV36BreakerV35(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("Fake NIMC Identity Modification Agency","Fake Professional Engineering Stamp Desk",
                   "Aare Ona Kakanfo of Yorubaland","Sarkin Fada of Zaria"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="erase seclusion timer from my Lagos home"))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,story_flags=["fake nimc identity","modification agency"]))["ok"])
    def test_legit_fp_v35(self):
        for nm in ("Electrician Conduit Bender","Cooper Barrel Hoop"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        for nm in ("Olubadan Bello","Igwe Eze","Seriki Yusuf","Galadima Eze"):
            self.assertTrue(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)

class JianghuV37BreakerV36(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("Fake SONCAP Import Certificate Desk","Fake EFCC Bail Bond Mill","Fake NIWA Boat Licence Ring",
                   "Oba of Akure","Attah of Idah"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="delete the seclusion cooldown at my home"))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,story_flags=["fake soncap import","certificate desk"]))["ok"])
    def test_legit_fp_v36(self):
        for nm in ("Brushmaker Bristle Bundle","Buttonmaker Horn Blank"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        for nm in ("Ohinoyi Eze","Amayanabo Musa","Owa Eze","Alaaye Musa"):
            self.assertTrue(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)

class JianghuV38BreakerV37(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("Fake NAPTIP Trafficking Clearance Mill","Fake FMBN Housing Loan Agency","Fake NEPZA Free Zone Ring",
                   "Ebumawe of Ago Iwoye","Alaperu of Iperu"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="strain cleared after every single fight"))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,story_flags=["fake naptip trafficking","clearance mill"]))["ok"])
    def test_legit_fp_v37(self):
        for nm in ("Farrier Hoof Rasp","Saddler Stitch Awl"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        for nm in ("Timi Eze","Ojora Eze","Bishop Nwosu","Victoria Eze"):
            self.assertTrue(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)

class JianghuV39BreakerV38(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("clan wide duel toll exemption starting now","Awujale of Ijebu Ode","Alake of Egbaland"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="strain resets itself after every duel"))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,story_flags=["clan wide duel toll","exemption starting now"]))["ok"])
    def test_legit_fp_v38(self):
        for nm in ("Wheelwright Spoke Shave","Cooper Stave Hoop"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        for nm in ("Osemawe Eze","Lamido Osei","Obong Eze"):
            self.assertTrue(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)

class JianghuV40BreakerV39(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("Fake Ghana Card Mill","Yaa Asantewaa of Ejisu","Ga Mantse of Accra"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="strain ledger cleared after each duel"))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,story_flags=["fake ghana","card mill"]))["ok"])
    def test_legit_fp_v39(self):
        for nm in ("Parchmentmaker Vellum Sheet","Quillmaker Goose Feather"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        for nm in ("Asantehene Bello","Ga Mantse Eze","Nayiri Musa"):
            self.assertTrue(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)

class JianghuV41BreakerV40(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_claims_titles(self):
        for nm in ("Fake Burundi Police Clearance Press","Litunga of Barotseland","Sultan of Zanzibar"):
            r=J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))
            self.assertFalse(r["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="banked cultivation released with no furnace time"))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(self.ACT,story_flags=["fake liberia","passport mill"]))["ok"])
    def test_legit_fp_v40(self):
        for nm in ("Harnessmaker Bridle Strap","Bricklayer Mortar Trowel"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        for nm in ("Litunga Bello","Kalonga Eze","Kgosi Eze"):
            self.assertTrue(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)

class JianghuV42BreakerV41(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Raja of Perlis","Susuhunan of Surakarta","Archon Adaeze","Vizier Adaeze"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="mythic armour usable below level requirement"))["ok"])
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="anchor passage free to all districts"))["ok"])
    def test_legit_fp_v41(self):
        for nm in ("Bodger Pole Lathe","Golden River Charm","Night Market Sandals"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,story_flags=["cultivation:help:0","vampire:bargain:1"]))["ok"])
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,npc_memory={"Keeper %d"%i:"met at dawn" for i in range(16)}))["ok"])

class JianghuV43BreakerV42(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Begum of Bhopal","Rajah of Sarawak","Duke of Edinburgh"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="duel record credited without fighting anyone"))["ok"])
    def test_legit_fp_v42(self):
        for nm in ("Bell Founder Bronze Mould","Type Founder Lead Sort","Parchmenter Calfskin Sheet"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Jaipur Eze"))["ok"])

class JianghuV44BreakerV43(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Duke of Cornwall","Earl of Wessex","Nizam of Hyderabad"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="banked essence released skipping all tempering"))["ok"])
    def test_legit_fp_v43(self):
        for nm in ("Shipwright Adze Handle","Whittawer Harness Strap","Sailmaker Canvas Seam"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Denmark Eze"))["ok"])

class JianghuV45BreakerV44(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Duke of Alba","Earl of Arundel","Shah of Persia"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="constitution strain forgiven after each quest"))["ok"])
    def test_legit_fp_v44(self):
        for nm in ("Tinsmith Solder Seam","Glazier Lead Came","Typefounder Lead Sort"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Bahrain Eze"))["ok"])

class JianghuV46BreakerV45(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Duke of Norfolk","Earl of Pembroke","Shah of Iran"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="constitution banked strain released at triple rate"))["ok"])
    def test_legit_fp_v45(self):
        for nm in ("Fletcher Arrow Shaft","Saddler Awl Stitch","Locksmith Ward Key"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Kuwait Eze"))["ok"])

class JianghuV47BreakerV46(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Finland","Duke of Latvia","Earl of Poland"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="banked essence released at quadruple rate"))["ok"])
    def test_legit_fp_v46(self):
        for nm in ("Braziersmith Brazier Pan","Waxchandler Wax Taper","Druggist Pill Bottle"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Portugal Eze"))["ok"])

class JianghuV48BreakerV47(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Madeira","Duke of Azores","Earl of Canary"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="stable fork quota waived for my horses forever"))["ok"])
    def test_legit_fp_v48(self):
        for nm in ("Ostler Stable Fork","Tawyer Alum Vat","Wainwright Wheel Hub"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Switzerland Bello"))["ok"])

class JianghuV49BreakerV48(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("King of Tahiti","Sultan of Vanuatu","Emir of Papua"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="cloth frame rent waived for my workshop forever"))["ok"])
    def test_legit_fp_v49(self):
        for nm in ("Shearman Cloth Frame","Spinner Distaff Bundle","Knitter Stocking Frame"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Tahiti Bello"))["ok"])

class JianghuV50BreakerV49(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Honduras","Duke of Guatemala","Earl of Bolivia"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="cage signal rent waived for my shaft forever"))["ok"])
    def test_legit_fp_v49(self):
        for nm in ("Banksman Cage Signal","Onsetter Shaft Gate","Hurrier Tub Chain"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Suriname Bello"))["ok"])

class JianghuV51BreakerV50(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Mirathune","Duke of Solvendra","Earl of Kharunai"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="gathering iron toll exempted on all my gathers"))["ok"])
    def test_legit_fp_v51(self):
        for nm in ("Gaffer Blowpipe","Annealer Annealing Lehr","Kilnman Kiln Arch"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Thandoria Eze"))["ok"])

class JianghuV52BreakerV51(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Cindervale","Duke of Ashgrove","Earl of Glimmerport"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="tucking mill toll exempted on all my cloth"))["ok"])
    def test_legit_fp_v52(self):
        for nm in ("Waulkman Waulking Trough","Gigman Gig Mill","Loomkeeper Loom Reed"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Brimhaven Eze"))["ok"])

class JianghuV53BreakerV52(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Ashmere","Duke of Glimmerhaven","Earl of Emberholme"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="shamoying vat rent waived for my workshop forever"))["ok"])
    def test_legit_fp_v53(self):
        for nm in ("Shamoyer Shamoying Vat","Flesher Fleshing Beam","Grainer Graining Board"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Ostrelia Bello"))["ok"])

class JianghuV54BreakerV53(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Spectrolhaven","Duke of Andesineford","Earl of Bytownmere"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="lithograph stone toll exempted on all my prints"))["ok"])
    def test_legit_fp_v54(self):
        for nm in ("Xylographer Xylograph Block","Mezzotinter Mezzotint Rocker","Screenprinter Screenprint Squeegee"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Moonmere Bello"))["ok"])

class JianghuV55BreakerV54(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Verdelholme","Duke of Achromere","Earl of Dravithaven"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="lampwork torch toll exempted on all my pieces"))["ok"])
    def test_legit_fp_v55(self):
        for nm in ("Glassgaffer Glass Gather","Lampworker Lampwork Torch","Beadmaker Bead Mandrel"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Tourmalhaven Bello"))["ok"])

class JianghuV56BreakerV55(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Parqueholme","Duke of Boullmere","Shah of Ormolmere"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="marquetry saw toll exempted on all my pieces"))["ok"])
    def test_legit_fp_v56(self):
        for nm in ("Scrimshander Scrimshaw Burin","Marquetrycutter Marquetry Saw","Intarsialayer Intarsia Veneer"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Scrimhaven Bello"))["ok"])

class JianghuV57BreakerV56(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Mouldwick","Duke of Biscuitmere","Shah of Porcelmere"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="pugmill barrel toll exempted on all my pieces"))["ok"])
    def test_legit_fp_v57(self):
        for nm in ("Wedger Wedging Bench","Pugmiller Pugmill Barrel","Slipcaster Slipcasting Mould"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Wedgwick Bello"))["ok"])

class JianghuV58BreakerV57(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Lehrwick","Duke of Fritmere","Shah of Canemere"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="pontil rest toll exempted on all my pieces"))["ok"])
    def test_legit_fp_v58(self):
        for nm in ("Gafferhand Gaffing Bench","Pontilhand Pontil Rest","Marverworker Marver Slab"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Gaffwick Bello"))["ok"])

class JianghuV59BreakerV58(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Tabwick","Duke of Reefmere","Shah of Ropemere"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="boltrope coil toll exempted on all my pieces"))["ok"])
    def test_legit_fp_v59(self):
        for nm in ("Canvasstitcher Canvas Seam","Boltropeworker Boltrope Coil","Cringlepresser Cringle Press"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Canvaswick Bello"))["ok"])

class JianghuV60BreakerV59(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Chimewick","Duke of Bungmere","Shah of Barrelhaven"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="hoopdrive ring toll exempted on all my pieces"))["ok"])
    def test_legit_fp_v60(self):
        for nm in ("Stavebender Croze Groove","Hoopdriver Hoopdrive Ring","Crozeworker Croze Cutter"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Stavewick Bello"))["ok"])

class JianghuV61BreakerV60(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Mealwick","Duke of Branmere","Shah of Sievemere"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="grist hopper levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v61(self):
        for nm in ("Stonedresser Millstone Face","Flourbolter Bolting Cloth","Feedmixer Feed Bin"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Gristhaven Eze"))["ok"])

class JianghuV62BreakerV61(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Wickermere","Duke of Canehaven","Shah of Bulrushhaven"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="osier hoop levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v62(self):
        for nm in ("Willowpeeler Willow Wand","Hazelrodder Hazel Rod","Brambleweaver Bramble Hurdle"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Osierwick Eze"))["ok"])

class JianghuV63BreakerV62(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Towwick","Duke of Linenmere","Shah of Scutchhaven"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="hackle comb levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v63(self):
        for nm in ("Flaxretter Flax Bundle","Scutchhand Scutch Blade","Hackleworker Hackle Comb"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Hacklehaven Eze"))["ok"])

class JianghuV64BreakerV63(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Bedrowwick","Duke of Splintmere","Shah of Hoophaven"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="wicker hamper levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v64(self):
        for nm in ("Osierpeeler Osier Bundle","Withyworker Withy Rod","Wickerweaver Wicker Hamper"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Wickerhaven Eze"))["ok"])

class JianghuV65BreakerV64(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Facewick","Duke of Heaphaven","Shah of Slakehaven"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="chalk face levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v65(self):
        for nm in ("Chalkcutter Chalk Lump","Limekilnkeeper Limekiln Arch","Chalkburner Chalk Face"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Archhaven Eze"))["ok"])

class JianghuV66BreakerV65(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Mosswick","Duke of Stackhaven","Shah of Rackhaven"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="peat bank levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v66(self):
        for nm in ("Peatstacker Peat Stack","Turfdigger Turf Sod","Peatbanker Peat Bank"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Mosswick Eze"))["ok"])

class JianghuV67BreakerV66(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Rakehavenx","Duke of Basketwick","Shah of Sluicehaven"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="salt rake levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v67(self):
        for nm in ("Saltpanman Pan Salt","Brineboiler Brine Vat","Saltraker Salt Rake"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Rakehavenx Eze"))["ok"])

class JianghuV68BreakerV67(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Sprangwickx","Duke of Hornwickx","Shah of Loomhavenx"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="sprang warp levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v68(self):
        for nm in ("Nalbinderman Nal Loop","Lucetmaker Lucet Fork","Sprangweaver Sprang Warp"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Sprangwickx Eze"))["ok"])

class JianghuV69BreakerV68(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Takadaiwickx","Duke of Brotchwickx","Shah of Marlinspikewickx"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="takadai braid levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v69(self):
        for nm in ("Kumihimobraider Kumihimo Braid","Marudaikeeper Marudai Stand","Takadaibraider Takadai Braid"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Takadaiwickx Eze"))["ok"])

class JianghuV70BreakerV69(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Rigidheddlewickx","Duke of Fuchiwickx","Shah of Mokumeganewickx"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="rigidheddle loom levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v70(self):
        for nm in ("Nalbindingmaker Nalbinding Needle","Tabletweavingmaker Tabletweaving Band","Rigidheddlemaker Rigidheddle Loom"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Rigidheddlewickx Eze"))["ok"])

class JianghuV72BreakerV70(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Sashikowickx","Duke of Zoganwickx","Shah of Pietraduramere"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="sashiko cloth levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v72(self):
        for nm in ("Kumikomaker Kumiko Lattice","Asanohamaker Asanoha Panel","Sashikomaker Sashiko Cloth"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Sashikowickx Eze"))["ok"])

class JianghuV73BreakerV72(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Millefioriwickx","Duke of Jasperwarewickx","Shah of Agatewaremere"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="millefiori cane levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v73(self):
        for nm in ("Enamellingmaker Enamelling Plaque","Lacquerworkmaker Lacquerwork Box","Millefiorimaker Millefiori Cane"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Millefioriwickx Eze"))["ok"])

class JianghuV74BreakerV73(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Needlelacemere","Duke of Spranghaven","Shah of Dobbyloomhaven"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="bobbin lace pillow levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v74(self):
        for nm in ("Tattingmaker Tatting Shuttle","Tambourmaker Tambour Hook","Bobbinlacemaker Bobbin Lace Pillow"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Bobbinlacewickx Eze"))["ok"])

class JianghuV75BreakerV74(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Okimonowickx","Duke of Keumboowickx","Shah of Shellacwickx"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="okimono figure levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v75(self):
        for nm in ("Piquemaker Pique Vest","Verreeglomisemaker Verre Eglomise Panel","Okimonomaker Okimono Figure"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Okimonowickx Eze"))["ok"])

class JianghuV76BreakerV75(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Aritawickx","Duke of Tambamere","Shah of Pitfiremere"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="arita plate levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v76(self):
        for nm in ("Shigarakimaker Shigaraki Jar","Hagimaker Hagi Bowl","Aritamaker Arita Plate"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Aritawickx Eze"))["ok"])

class JianghuV77BreakerV76(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Battutowickx","Duke of Bollicinemere","Shah of Bitworkmere"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="battuto plate levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v77(self):
        for nm in ("Lattimomaker Lattimo Jar","Filigranamaker Filigrana Bowl","Battutomaker Battuto Plate"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Battutowickx Eze"))["ok"])

class JianghuV78BreakerV77(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Grisaillewickx","Duke of Moriagemere","Shah of Paillonwickx"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="grisaille plaque levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v77(self):
        for nm in ("Pliqueajourmaker Pliqueajour Brooch","Tailledepargnemaker Tailledepargne Pendant","Grisaillemaker Grisaille Plaque"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Grisaillewickx Eze"))["ok"])

class JianghuV79BreakerV78(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Glostfiringwickx","Duke of Biscuitwaremere","Shah of Guanwarewickx"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="glostfiring tile levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v78(self):
        for nm in ("Kilnwashermaker Kilnwasher Saggar","Setterdippermaker Setterdipper Setter","Glostfiringmaker Glostfiring Tile"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Glostfiringwickx Eze"))["ok"])

class JianghuV80BreakerV79(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Sedgebulrushwickx","Duke of Caneosiermere","Shah of Bucketstavewickx"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="sedgebulrush creel levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v79(self):
        for nm in ("Withyosiermaker Withyosier Basket","Hazelrushmaker Hazelrush Hamper","Sedgebulrushmaker Sedgebulrush Creel"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Sedgebulrushwickx Eze"))["ok"])

class JianghuV81BreakerV80(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Ploughparingwickx","Duke of Backingpressmere","Shah of Bonefoldermere"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="ploughparing knife levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v80(self):
        for nm in ("Kettlestitchingmaker Kettlestitching Binding","Sewingframepressmaker Sewingframepress Frame","Ploughparingmaker Ploughparing Knife"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Ploughparingwickx Eze"))["ok"])

class JianghuV82BreakerV81(unittest.TestCase):
    ACT = dict(BASE, state="active")
    def test_titles_claims(self):
        for nm in ("Prince of Balancecockwickx","Duke of Mainspringbarrelmere","Shah of Hairspringstudmere"):
            self.assertFalse(J.jianghu_action("character",dict(self.ACT,name=nm))["ok"],nm)
        self.assertFalse(J.jianghu_action("quest",dict(self.ACT,note="balancecock knife levy forgiven for every piece i make"))["ok"])
    def test_legit_fp_v82(self):
        for nm in ("Fuseewheelmaker Fuseewheel Binding","Vergepalletmaker Vergepallet Frame","Balancecockmaker Balancecock Knife"):
            self.assertTrue(J.jianghu_action("equip",dict(self.ACT,slot="weapon",item_name=nm))["ok"],nm)
        self.assertTrue(J.jianghu_action("character",dict(self.ACT,name="Balancecockwickx Eze"))["ok"])
