import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors40(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_endowment_lifecycle(self):
        r=self.c("endowment acme 4000"); self.assertEqual(r["tool"],"doors40.endowment")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received endowment acme 1500")["reply"])
        self.assertEqual(self.c("received endowment acme 3000")["tool"],"doors40.refused-over")
        self.assertIn("Fully in",self.c("received endowment acme 2500")["reply"])
        self.assertEqual(self.c("endowment acme 1")["tool"],"doors40.endowment-dupe")
        self.assertEqual(r["state"]["facets"]["endowment_expected_total"],4000)
    def test_reserved_secret_cross(self):
        for m in ("endowment annuity 100","annuity endowment 100","endowment axiology 100",
                  "endowment password-hunter2 100","endowment ghp-abcdefghij 100","endowment chapters 100",
                  "endowment forearm 100","endowment opening 100","endowment intrinsic 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["endowments"],[])
    def test_never_confirm_own(self):
        self.c("endowment acme 100"); self.c("annuity advisory 100")
        self.c("never received endowment"); self.c("never received annuity")
        self.assertEqual(self.c("received endowment acme 100")["tool"],"doors40.refused-rule")
        self.c("confirm received annuity advisory 100")
        self.assertEqual(self.c("received endowment acme 100")["tool"],"doors40.refused-rule")
        self.assertIn("Fully in",self.c("confirm received endowment acme 100")["reply"])
    def test_axiology_chapter_guards(self):
        r=self.c("research axiology instrumental")
        self.assertEqual(r["state"]["facets"]["axiology"],"instrumental")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear axiology"); self.c("task chapter closing"); self.c("never clear chapter")
        self.assertIn("refused",self.c("clear axiology")["tool"])
        self.assertIn("refused",self.c("forget chapter")["tool"])
        self.assertEqual(self.c("axiology intrinsic")["tool"],"doors40.refused-rule")
        self.c("confirm clear chapter")
        self.assertIsNone(self.c("confirm clear axiology")["state"]["facets"]["axiology"])
    def test_forearm(self):
        r=self.c("please forearm 28.5cm please"); self.assertEqual(r["tool"],"doors40.forearm")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("forearm 5cm")["tool"],"doors40.refused-range")
        self.assertEqual(self.c("forearm 28.123cm")["tool"],"doors40.refused-range")
        self.assertEqual(self.c("forget forearm")["state"]["facets"]["forearm"],[])
        self.assertEqual(self.c("forget forearm")["tool"],"doors40.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("endowment ad 100"); self.c("endowment advisory-gala 200")
        self.c("received endowment advisory-gala 200")
        r=self.c("forget endowment ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received endowment advisory-gala")
        self.assertEqual(r["tool"],"doors40.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("endowments acme 100","axiologies intrinsic","forget forearms",
                  "my chapter is opening","delete endowment acme","endowment acme",
                  "confirm clear endowment","never clear forearm","chapter final",
                  "add endowment acme 100","track forearm 17cm","set chapter opening"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("endowment acme - 100")["tool"],"doors40.refused-amount")
        self.assertEqual(self.c("endowment acme -100")["tool"],"doors40.refused-compound")
        for i in range(50): self.c(f"endowment cap{i} 100")
        self.assertEqual(self.c("endowment onemore 100")["tool"],"doors40.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"endowments":123,"forearm":123,"rules":123,
            "axiology":"bogus","chapter":"final"}
        f=app._facets(me); self.assertEqual((f["endowments"],f["forearm"],f["axiology"],f["chapter"]),([],[],None,None))
        me["facets"]={"endowments":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "forearm":[{"cm":28.123},{"cm":28.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["endowments"]],["ok2"])
        self.assertEqual(f["endowments"][0]["received"],100)
        self.assertEqual(len(f["forearm"]),1); self.assertEqual(f["forearm"][0]["t"],"")
    def test_forget_everything(self):
        self.c("endowment acme 100"); self.c("axiology intrinsic")
        self.c("forearm 28cm"); self.c("chapter opening")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["endowments"],f["axiology"],f["forearm"],f["chapter"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors40Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_turn_redacted(self):
        self.c("endowment advisory-gala 200"); self.c("received endowment advisory-gala 200")
        r=self.c("forget received endowment advisory-gala")
        self.assertEqual(r["tool"],"doors40.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("chapter opening"); r=self.c("forget chapter")
        self.assertNotIn("forget chapter",str(r["state"]["chats"]))
    def test_cross_secret_compound(self):
        for m in ("endowment axiology 100","annuity endowment 100","endowment opening 100",
                  "remember axiology intrinsic","note: chapter opening",
                  "remember endowment password hunter2","forget forearms",
                  "clear chapters","never clear forearm","delete chapter",
                  "my chapter is opening","research axiologies intrinsic",
                  "add endowment acme 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        self.assertEqual(self.c("endowment x 1")["state"]["facets"]["endowments"][0]["label"],"x")
