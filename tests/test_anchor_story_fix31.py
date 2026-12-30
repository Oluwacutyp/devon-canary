import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import jianghu as J
BASE={"name":"Adaeze","path":"cultivation","district":"Ikeja","home_district":"Lekki","state":"active","stress":50}
class AnchorStory(unittest.TestCase):
    def test_character_anchor_validated(self):
        c=J.jianghu_action("character",dict(BASE))["character"]
        self.assertEqual(c["home_anchor"]["district"],"Lekki")
        self.assertEqual(c["home_anchor"]["city"],"Lagos")
        self.assertTrue(c["home_anchor"]["anchor_id"])
        self.assertFalse(J.jianghu_action("character",dict(BASE,home_district="Nowhere"))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(BASE,home_district=[]))["ok"])
    def test_return_home_travel_and_relief(self):
        r=J.jianghu_action("return_home",dict(BASE))
        self.assertTrue(r["ok"],r); self.assertEqual(r["character"]["district"],"Lekki")
        self.assertGreater(r["anchor"]["travel_stress"],0)
        self.assertGreater(r["anchor"]["relief"],0)
    def test_anchor_gate_and_set_home_seclusion(self):
        self.assertFalse(J.jianghu_action("set_home",dict(BASE))["ok"])
        r=J.jianghu_action("set_home",dict(BASE,state="seclusion"))
        self.assertTrue(r["ok"],r); self.assertEqual(r["character"]["home_district"],"Ikeja")
        self.assertFalse(J.jianghu_action("return_home",dict(BASE,stress=109))["ok"])
    def test_story_branch_npc_memory(self):
        s=J.jianghu_action("story",dict(BASE))
        self.assertTrue(s["ok"],s); self.assertEqual(s["scene"]["district"],"Lekki")
        self.assertTrue(s["scene"]["npc"]["name"]); self.assertGreaterEqual(len(s["scene"]["choices"]),2)
        choice=s["scene"]["choices"][0]["id"]
        r=J.jianghu_action("story_choice",dict(BASE,choice=choice,scene_id=s["scene"]["id"]))
        self.assertTrue(r["ok"],r)
        mem=r["character"]["npc_memory"]; self.assertTrue(mem)
        s2=J.jianghu_action("story",dict(BASE,npc_memory=mem,story_flags=r["character"]["story_flags"]))
        self.assertTrue(s2["scene"]["npc"]["remembers"])
    def test_story_choice_validated(self):
        self.assertFalse(J.jianghu_action("story_choice",dict(BASE,choice="bogus"))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(BASE,npc_memory={"x":"y"*600}))["ok"])
        self.assertFalse(J.jianghu_action("character",dict(BASE,story_flags=["x"]*40))["ok"])
    def test_quest_board_anchor(self):
        q=J.jianghu_action("quests",dict(BASE,stress=100))
        self.assertTrue(any(x["source"].startswith("anchor:") for x in q["quests"]),q)
if __name__=="__main__": unittest.main()

class StalePane(unittest.TestCase):
    def test_navigate_mid_reply_no_wrong_pane_paint(self):
        src=open(os.path.join(os.path.dirname(__file__),"..","app.py")).read()
        i=src.index("wait.settle(d.reply");seg=src[i-300:i+200]
        self.assertIn("_idemChat",seg)
        self.assertIn("replyPing(d.reply,_idemChat)",seg)  # fix60: fix59 reply-ping routing pin
