import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import jianghu as J
BASE={"name":"Adaeze","path":"cultivation","district":"Ikeja","home_district":"Lekki","state":"active","stress":20,"xp":300,"banked_xp":40}
class ModesField(unittest.TestCase):
    def test_character_mode_field_validated(self):
        c=J.jianghu_action("character",dict(BASE))["character"]
        self.assertEqual(c["world_mode"],"living")
        self.assertEqual(c["universal_field"]["mode"],"living")
        self.assertIn("district_resonance",c["universal_field"])
        self.assertFalse(J.jianghu_action("character",dict(BASE,world_mode="admin_god"))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(BASE,world_mode=[]))["ok"])
        w=J.jianghu_action("world",{})["world"]
        self.assertIn("surge",w["world_modes"]); self.assertIn("dormant",w["world_modes"])
    def test_surge_field_quests_combat_story(self):
        living=J.jianghu_action("quest",dict(BASE,kind="hunt"))["quest"]
        surge=J.jianghu_action("quest",dict(BASE,kind="hunt",world_mode="surge"))["quest"]
        self.assertGreater(surge["stress_cost"],living["stress_cost"])
        self.assertGreater(surge["xp_reward"],living["xp_reward"])
        self.assertEqual(surge["field"]["mode"],"surge")
        cb=J.jianghu_action("combat",dict(BASE,world_mode="surge",seed=1))
        self.assertTrue(cb["ok"],cb); self.assertGreater(cb["combat"]["stress_cost"],24-12)
        self.assertEqual(cb["combat"]["field"]["mode"],"surge")
        sc=J.jianghu_action("story",dict(BASE,world_mode="surge"))["scene"]
        self.assertEqual(sc["field"]["mode"],"surge")
        self.assertGreater(sc["choices"][0]["stress_cost"],16)
    def test_stillness_relief_temper(self):
        r=J.jianghu_action("temper",dict(BASE,state="seclusion",world_mode="stillness",stress=90))
        self.assertTrue(r["ok"],r); self.assertGreater(r["stress_shed"],40)
    def test_set_mode_seclusion_cost_carry(self):
        self.assertFalse(J.jianghu_action("set_mode",dict(BASE,mode="surge"))["ok"])
        r=J.jianghu_action("set_mode",dict(BASE,state="seclusion",mode="surge"))
        self.assertTrue(r["ok"],r); c=r["character"]
        self.assertEqual(c["world_mode"],"surge")
        self.assertEqual(c["xp"],BASE["xp"]); self.assertEqual(c["banked_xp"],BASE["banked_xp"])
        self.assertGreater(c["stress"],BASE["stress"])
        self.assertEqual(c["constitution"],J.constitution_for("cultivation",c["level"]))
        self.assertFalse(J.jianghu_action("set_mode",dict(BASE,state="seclusion",mode="admin"))["ok"])
        self.assertFalse(J.jianghu_action("set_mode",dict(BASE,state="seclusion",mode="surge",stress=109))["ok"])
    def test_dormant_world_no_privilege_leak(self):
        c=J.jianghu_action("character",dict(BASE,world_mode="dormant",vip="sovereign"))["character"]
        self.assertEqual(c["vip_effective"],"none")
        self.assertFalse(J.jianghu_action("character",dict(BASE,path="lagos_warden",world_mode="dormant"))["ok"])
        self.assertFalse(J.jianghu_action("quest",dict(BASE,world_mode="dormant"))["ok"])
        self.assertFalse(J.jianghu_action("combat",dict(BASE,world_mode="dormant"))["ok"])
        self.assertFalse(J.jianghu_action("decide",dict(BASE,world_mode="dormant",choice="accept"))["ok"])
        q=J.jianghu_action("quests",dict(BASE,world_mode="dormant"))["quests"]
        self.assertTrue(any(x["source"].startswith("world:dormant") for x in q),q)
        # exit dormant not stuck: dormant character may wake world
        r=J.jianghu_action("set_mode",dict(BASE,state="dormant",world_mode="dormant",mode="living"))
        self.assertTrue(r["ok"],r); self.assertEqual(r["character"]["world_mode"],"living")
    def test_app_persistence_seam(self):
        src=open(os.path.join(os.path.dirname(__file__),"..","app.py")).read()
        i=src.index("def jianghu_api"); seg=src[i:i+3500]
        self.assertIn('"world_mode"',seg); self.assertIn('"set_mode"',seg)
if __name__=="__main__": unittest.main()
