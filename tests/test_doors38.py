import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors38(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_pension_lifecycle(self):
        r=self.c("pension acme 4000"); self.assertEqual(r["tool"],"doors38.pension")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received pension acme 1500")["reply"])
        self.assertEqual(self.c("received pension acme 3000")["tool"],"doors38.refused-over")
        self.assertIn("Fully in",self.c("received pension acme 2500")["reply"])
        self.assertEqual(self.c("pension acme 1")["tool"],"doors38.pension-dupe")
        self.assertEqual(r["state"]["facets"]["pension_expected_total"],4000)
    def test_reserved_secret_cross(self):
        for m in ("pension dividend 100","dividend pension 100","pension ontology 100",
                  "pension password-hunter2 100","pension ghp-abcdefghij 100","pension horizons 100",
                  "pension thigh 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["pensions"],[])
    def test_never_confirm_own(self):
        self.c("pension acme 100"); self.c("dividend advisory 100")
        self.c("never received pension"); self.c("never received dividend")
        self.assertEqual(self.c("received pension acme 100")["tool"],"doors38.refused-rule")
        self.c("confirm received dividend advisory 100")
        self.assertEqual(self.c("received pension acme 100")["tool"],"doors38.refused-rule")
        self.assertIn("Fully in",self.c("confirm received pension acme 100")["reply"])
    def test_ontology_horizon_guards(self):
        r=self.c("research ontology nested")
        self.assertEqual(r["state"]["facets"]["ontology"],"nested")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear ontology"); self.c("task horizon dusk"); self.c("never clear horizon")
        self.assertIn("refused",self.c("clear ontology")["tool"])
        self.assertIn("refused",self.c("forget horizon")["tool"])
        self.assertEqual(self.c("ontology flat")["tool"],"doors38.refused-rule")
        self.c("confirm clear horizon")
        self.assertIsNone(self.c("confirm clear ontology")["state"]["facets"]["ontology"])
    def test_thigh(self):
        r=self.c("please thigh 55.5cm please"); self.assertEqual(r["tool"],"doors38.thigh")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("thigh 5cm")["tool"],"doors38.refused-range")
        self.assertEqual(self.c("thigh 55.123cm")["tool"],"doors38.refused-range")
        self.assertEqual(self.c("forget thigh")["state"]["facets"]["thigh"],[])
        self.assertEqual(self.c("forget thigh")["tool"],"doors38.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("pension ad 100"); self.c("pension advisory-gala 200")
        self.c("received pension advisory-gala 200")
        r=self.c("forget pension ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received pension advisory-gala")
        self.assertEqual(r["tool"],"doors38.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("pensions acme 100","ontologies nested","forget thighs",
                  "my horizon is dawn","delete pension acme","pension acme",
                  "confirm clear pension","never clear thigh","horizon sometimes",
                  "add pension acme 100","track thigh 55cm","set horizon dawn"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("pension acme - 100")["tool"],"doors38.refused-amount")
        self.assertEqual(self.c("pension acme -100")["tool"],"doors34.refused-compound")
        for i in range(50): self.c(f"pension cap{i} 100")
        self.assertEqual(self.c("pension onemore 100")["tool"],"doors38.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"pensions":123,"thigh":123,"rules":123,
            "ontology":"bogus","horizon":"nightly"}
        f=app._facets(me); self.assertEqual((f["pensions"],f["thigh"],f["ontology"],f["horizon"]),([],[],None,None))
        me["facets"]={"pensions":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "thigh":[{"cm":55.123},{"cm":55.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["pensions"]],["ok2"])
        self.assertEqual(f["pensions"][0]["received"],100)
        self.assertEqual(len(f["thigh"]),1); self.assertEqual(f["thigh"][0]["t"],"")
    def test_forget_everything(self):
        self.c("pension acme 100"); self.c("ontology flat")
        self.c("thigh 55cm"); self.c("horizon dawn")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["pensions"],f["ontology"],f["thigh"],f["horizon"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors38Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_dupe_normalization_and_leading_hyphen(self):
        self.c("pension a-b 100")
        self.assertEqual(self.c("pension a--b 200")["tool"],"doors38.pension-dupe")
        self.assertIn("refused",self.c("pension -acme 100")["tool"])
        self.assertEqual(len(self.c("pension x 1")["state"]["facets"]["pensions"]),2)
    def test_secret_concat_split_and_enum_labels(self):
        for m in ("pension passwordhunter2 100","pension hunter2password 100",
                  "pension pass-word hunter2 100","pension divi-dend 100",
                  "pension flat 100","pension dawn 100","pension clear 100",
                  "pension acme minus 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["pensions"],[])
        r=self.c("received pension hunter2password 100")
        self.assertNotIn("hunter2",r["reply"])
    def test_alt_verb_fallthrough(self):
        for m in ("my pension acme 100","my horizon dawn","record pension acme 100",
                  "change horizon to dusk","remember that pension acme is 100",
                  "note that pension acme 100","kindly delete pension acme"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_never_redeclare_after_confirm_and_title(self):
        self.c("ontology flat"); self.c("never clear ontology")
        self.c("confirm clear ontology")
        self.assertEqual(self.c("ontology nested")["tool"],"doors38.refused-rule")
        r=self.c("forget everything")
        self.assertEqual(r["state"]["facets"]["ontology"],None)
    def test_thigh_cap_and_forget_ns(self):
        for i in range(50): self.c("thigh 55cm")
        self.assertEqual(self.c("thigh 55cm")["tool"],"doors38.refused-cap")
        self.assertEqual(self.c("forget thigh")["tool"],"doors38.forget")
