import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import jianghu as J
# xp_for_level(11) is next-stage threshold from stage0 (levels1-10)
NEED = J.xp_for_level(11)
BASE={"name":"Adaeze","path":"cultivation","district":"Ikeja","home_district":"Lekki","state":"active","stress":10,"xp":NEED-100,"banked_xp":150}
class Promotion(unittest.TestCase):
    def test_character_attributes_promotion_gate(self):
        c=J.jianghu_action("character",dict(BASE))["character"]
        self.assertIn("might",c["attributes"]); self.assertIn("spirit",c["attributes"])
        p=c["promotion"]; self.assertEqual(p["next_stage_level"],11)
        self.assertEqual(p["xp_needed"],100); self.assertTrue(p["banked_covers"])
        self.assertEqual(p["equipment_help"],0)
    def test_equipment_zero_help_except_soulbound(self):
        eq={"weapon":{"name":"Plain Blade","rarity":"rare"}}
        c=J.jianghu_action("character",dict(BASE,equipment=eq,xp=J.xp_for_level(17)))["character"]
        self.assertEqual(c["promotion"]["equipment_help"],0)
        eq2={"weapon":{"name":"Plain Blade","rarity":"rare","soulbound":True}}
        c2=J.jianghu_action("character",dict(BASE,equipment=eq2,xp=J.xp_for_level(17)))["character"]
        self.assertGreater(c2["promotion"]["equipment_help"],0)
        bad=J.jianghu_action("character",dict(BASE,equipment={"weapon":{"name":"X Blade","rarity":"rare","soulbound":"yes"}}))
        self.assertFalse(bad["ok"])
    def test_attribute_quest_trains(self):
        r=J.jianghu_action("attribute_quest",dict(BASE,attribute="might"))
        self.assertTrue(r["ok"],r); self.assertEqual(r["quest"]["attribute"],"might")
        self.assertEqual(r["character"]["attribute_training"]["might"],1)
        self.assertFalse(J.jianghu_action("attribute_quest",dict(BASE,attribute="luck"))["ok"])
        board=J.jianghu_action("quests",dict(BASE))["quests"]
        self.assertTrue(any(q["kind"]=="attribute" for q in board),board)
    def test_promote_releases_banked_end_to_end(self):
        # active cannot promote; seclusion can, releases exactly needed
        self.assertFalse(J.jianghu_action("promote",dict(BASE))["ok"])
        r=J.jianghu_action("promote",dict(BASE,state="seclusion"))
        self.assertTrue(r["ok"],r)
        self.assertEqual(r["banked_released"],100)
        self.assertEqual(r["character"]["banked_xp"],50)
        self.assertEqual(r["character"]["level"],11)
        self.assertEqual(r["character"]["stage"],"qi-gathering")
    def test_promote_gates(self):
        poor=dict(BASE,state="seclusion",banked_xp=50)
        self.assertFalse(J.jianghu_action("promote",poor)["ok"])
        dormant=dict(BASE,state="seclusion",world_mode="dormant")
        self.assertFalse(J.jianghu_action("promote",dormant)["ok"])
        bad=dict(BASE,attribute_training={"might":999})
        self.assertFalse(J.jianghu_action("character",bad)["ok"])
if __name__=="__main__": unittest.main()
