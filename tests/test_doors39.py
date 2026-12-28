import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors39(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_annuity_lifecycle(self):
        r=self.c("annuity acme 4000"); self.assertEqual(r["tool"],"doors39.annuity")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received annuity acme 1500")["reply"])
        self.assertEqual(self.c("received annuity acme 3000")["tool"],"doors39.refused-over")
        self.assertIn("Fully in",self.c("received annuity acme 2500")["reply"])
        self.assertEqual(self.c("annuity acme 1")["tool"],"doors39.annuity-dupe")
        self.assertEqual(r["state"]["facets"]["annuity_expected_total"],4000)
    def test_reserved_secret_cross(self):
        for m in ("annuity pension 100","pension annuity 100","annuity hermeneutics 100",
                  "annuity password-hunter2 100","annuity ghp-abcdefghij 100","annuity seasons 100",
                  "annuity wrist 100","annuity spring 100","annuity literal 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["annuities"],[])
    def test_never_confirm_own(self):
        self.c("annuity acme 100"); self.c("pension advisory 100")
        self.c("never received annuity"); self.c("never received pension")
        self.assertEqual(self.c("received annuity acme 100")["tool"],"doors39.refused-rule")
        self.c("confirm received pension advisory 100")
        self.assertEqual(self.c("received annuity acme 100")["tool"],"doors39.refused-rule")
        self.assertIn("Fully in",self.c("confirm received annuity acme 100")["reply"])
    def test_hermeneutics_season_guards(self):
        r=self.c("research hermeneutics contextual")
        self.assertEqual(r["state"]["facets"]["hermeneutics"],"contextual")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear hermeneutics"); self.c("task season autumn"); self.c("never clear season")
        self.assertIn("refused",self.c("clear hermeneutics")["tool"])
        self.assertIn("refused",self.c("forget season")["tool"])
        self.assertEqual(self.c("hermeneutics literal")["tool"],"doors39.refused-rule")
        self.c("confirm clear season")
        self.assertIsNone(self.c("confirm clear hermeneutics")["state"]["facets"]["hermeneutics"])
    def test_wrist(self):
        r=self.c("please wrist 17.5cm please"); self.assertEqual(r["tool"],"doors39.wrist")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("wrist 5cm")["tool"],"doors39.refused-range")
        self.assertEqual(self.c("wrist 17.123cm")["tool"],"doors39.refused-range")
        self.assertEqual(self.c("forget wrist")["state"]["facets"]["wrist"],[])
        self.assertEqual(self.c("forget wrist")["tool"],"doors39.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("annuity ad 100"); self.c("annuity advisory-gala 200")
        self.c("received annuity advisory-gala 200")
        r=self.c("forget annuity ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received annuity advisory-gala")
        self.assertEqual(r["tool"],"doors39.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("annuities acme 100","hermeneutic literal","forget wrists",
                  "my season is spring","delete annuity acme","annuity acme",
                  "confirm clear annuity","never clear wrist","season winter",
                  "add annuity acme 100","track wrist 17cm","set season spring"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("annuity acme - 100")["tool"],"doors39.refused-amount")
        self.assertEqual(self.c("annuity acme -100")["tool"],"doors39.refused-compound")
        for i in range(50): self.c(f"annuity cap{i} 100")
        self.assertEqual(self.c("annuity onemore 100")["tool"],"doors39.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"annuities":123,"wrist":123,"rules":123,
            "hermeneutics":"bogus","season":"winter"}
        f=app._facets(me); self.assertEqual((f["annuities"],f["wrist"],f["hermeneutics"],f["season"]),([],[],None,None))
        me["facets"]={"annuities":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "wrist":[{"cm":17.123},{"cm":17.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["annuities"]],["ok2"])
        self.assertEqual(f["annuities"][0]["received"],100)
        self.assertEqual(len(f["wrist"]),1); self.assertEqual(f["wrist"][0]["t"],"")
    def test_forget_everything(self):
        self.c("annuity acme 100"); self.c("hermeneutics literal")
        self.c("wrist 17cm"); self.c("season spring")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["annuities"],f["hermeneutics"],f["wrist"],f["season"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors39Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_turn_redacted(self):
        self.c("annuity advisory-gala 200"); self.c("received annuity advisory-gala 200")
        r=self.c("forget received annuity advisory-gala")
        self.assertEqual(r["tool"],"doors39.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("season spring"); r=self.c("forget season")
        self.assertNotIn("forget season",str(r["state"]["chats"]))
    def test_hermeneutic_singular(self):
        for m in ("annuity hermeneutic 100","annuity acme hermeneutic 100",
                  "pension hermeneutic 100","remember hermeneutic literal",
                  "note: hermeneutic literal","remember hermeneutic password hunter2",
                  "forget hermeneutic","clear hermeneutic","never clear hermeneutic",
                  "delete hermeneutic","my hermeneutic is literal",
                  "research hermeneutic literal","add hermeneutic literal"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        self.assertEqual(self.c("annuity x 1")["state"]["facets"]["annuities"][0]["label"],"x")
