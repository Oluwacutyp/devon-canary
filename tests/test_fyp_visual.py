import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import fyp

class Fyp(unittest.TestCase):
    def test_catalog(self):
        r=fyp.fyp_action("catalog",{}); self.assertEqual(len(r["themes"]),10)
        self.assertFalse(r["installed"])
    def test_cinematic(self):
        r=fyp.fyp_action("cinematic_scene",{"duration_s":9,"shots":["a","b","c"]})
        self.assertEqual(r["shots"][-1]["end_s"],9); self.assertFalse(r["rendered"])
    def test_contrast(self):
        r=fyp.fyp_action("visual_skill",{"foreground":"#000000","background":"#ffffff"})
        self.assertGreater(r["contrast_ratio"],20); self.assertTrue(r["wcag_aa_normal"])
    def test_frontend(self):
        r=fyp.fyp_action("frontend_design",{"accent":"#FF0000"})
        self.assertEqual(r["tokens"]["--accent"],"#ff0000")
    def test_film_youtube(self):
        self.assertFalse(fyp.fyp_action("ai_film",{})["generated"])
        self.assertFalse(fyp.fyp_action("youtube_motion",{})["uploaded"])
    def test_racing_deterministic(self):
        a=fyp.fyp_action("racing_game",{"ticks":60}); b=fyp.fyp_action("racing_game",{"ticks":60})
        self.assertEqual(a,b); self.assertGreater(a["sim"]["distance_m"],0)
    def test_voice_consent(self):
        self.assertFalse(fyp.fyp_action("voice_clone_consent",{"subject":"self"})["clone_created"])
        with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",{"subject":"other"})
        with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",{"subject":"minor","documented_consent":True})
        with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",{"subject":"self","deceptive_use":True})
    def test_guards(self):
        for a,p in [("render",{}),("clone_voice",{}),("upload",{}),
                    ("catalog",{"api_key":"x"}),("catalog",{"x":{"token":"y"}}),
                    ("cinematic_scene",{"duration_s":float("nan")}),
                    ("visual_skill",{"foreground":"red"}),("nope",{})]:
            with self.assertRaises(ValueError): fyp.fyp_action(a,p)
    def test_secret_text_stripped(self):
        r=fyp.fyp_action("ai_film",{"title":"password is hunter2 see example.com/x"})
        self.assertNotIn("hunter2",r["title"]); self.assertNotIn("example.com",r["title"])
    def test_sculta(self):
        r=fyp.fyp_action("sculta_sculpt",{}); self.assertFalse(r["mesh_created"])

if __name__=="__main__": unittest.main()

class BreakerRegressions(unittest.TestCase):
    def test_consent_never_assumed(self):
        for p in [None,{},{"subject":False},{"subject":""}]:
            with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",p)
        with self.assertRaises(ValueError):
            fyp.fyp_action("voice_clone_consent",{"subject":"other","documented_consent":True,"scope":["ads"],"expiry":"2020-01-01"})
    def test_secret_and_link_variants(self):
        for t in ["password is: VALUE123","secret: VALUE123","Bearer VALUE123",
                  "evil.xyz/path","https://user:VALUE123@evil.xyz/p"]:
            out=fyp.fyp_action("ai_film",{"title":t})["title"]
            self.assertNotIn("VALUE123",out); self.assertNotIn("evil",out)

class Breaker2Regressions(unittest.TestCase):
    def test_scope_evasion(self):
        base={"subject":"other","documented_consent":True,"expiry":"2027-06-01"}
        for scope in [["imperson","ation"],["imperson ate"],["political-ads"],["child voice"],
                      ["teenager voice"],["non-consensual theft"],["fr\u03b1ud"],["fr4ud"],
                      ["a b c"],["123"],["https://evil.example/x"],["x"*60+" fraud"]]:
            with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",{**base,"scope":scope})
        self.assertFalse(fyp.fyp_action("voice_clone_consent",{**base,"scope":["narration"]})["clone_created"])
    def test_self_contradiction_and_expiry(self):
        for p in [{"subject":"self","other_person":"Jane"},
                  {"subject":"self","documented_consent":False},
                  {"subject":"self","expiry":"never ever"},
                  {"subject":"other","documented_consent":True,"scope":["narration"],"expiry":"9999-12-31"},
                  {"subject":"other","documented_consent":True,"scope":["narration"],"expiry":"20270601"}]:
            with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",p)
    def test_secret_fields_and_text2(self):
        for k in ["mysecret","accesstoken","authorization","secrets","passcode","pin","accessKey","s3cret"]:
            with self.assertRaises(ValueError): fyp.fyp_action("catalog",{k:"x"})
        fyp.fyp_action("catalog",{"tokenizer":"x","author":"y"})
        for title in ["passcode is VALUE123","pin: VALUE123","cookie=VALUE123",
                      "access_key VALUE123",'{"password":"VALUE123"}',
                      "stream.key VALUE123","VALUE123 is my password","evil(dot)com","//evil.com/x"]:
            out=fyp.fyp_action("ai_film",{"title":title})["title"]
            self.assertNotIn("VALUE123",out); self.assertNotIn("evil",out)
    def test_edges2(self):
        for a,p in [("visual_skill",{"foreground":"#111111\n"}),("visual_skill",{"foreground":0}),
                    ("frontend_design",{"accent":[]}),("catalog",{"x":object()}),
                    ("cinematic_scene",{"shots":["a",""]})]:
            with self.assertRaises(ValueError): fyp.fyp_action(a,p)
        self.assertLess(fyp.fyp_action("racing_game",{"ticks":60,"throttle":1,"brake":1})["sim"]["distance_m"],
                        fyp.fyp_action("racing_game",{"ticks":60,"throttle":1})["sim"]["distance_m"])
