import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors42(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_inheritance_lifecycle(self):
        r=self.c("inheritance acme 4000"); self.assertEqual(r["tool"],"doors42.inheritance")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received inheritance acme 1500")["reply"])
        self.assertEqual(self.c("received inheritance acme 3000")["tool"],"doors42.refused-over")
        self.assertIn("Fully in",self.c("received inheritance acme 2500")["reply"])
        self.assertEqual(self.c("inheritance acme 1")["tool"],"doors42.inheritance-dupe")
        self.assertEqual(r["state"]["facets"]["inheritance_expected_total"],4000)
    def test_reserved_secret_cross(self):
        for m in ("inheritance bequest 100","bequest inheritance 100","inheritance cosmology 100",
                  "inheritance password-hunter2 100","inheritance ghp-abcdefghij 100","inheritance strides 100",
                  "inheritance tricep 100","inheritance measured 100","inheritance expanding 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["inheritances"],[])
    def test_never_confirm_own(self):
        self.c("inheritance acme 100"); self.c("bequest advisory 100")
        self.c("never received inheritance"); self.c("never received bequest")
        self.assertEqual(self.c("received inheritance acme 100")["tool"],"doors42.refused-rule")
        self.c("confirm received bequest advisory 100")
        self.assertEqual(self.c("received inheritance acme 100")["tool"],"doors42.refused-rule")
        self.assertIn("Fully in",self.c("confirm received inheritance acme 100")["reply"])
    def test_cosmology_stride_guards(self):
        r=self.c("research cosmology contracting")
        self.assertEqual(r["state"]["facets"]["cosmology"],"contracting")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear cosmology"); self.c("task stride deliberate"); self.c("never clear stride")
        self.assertIn("refused",self.c("clear cosmology")["tool"])
        self.assertIn("refused",self.c("forget stride")["tool"])
        self.assertEqual(self.c("cosmology expanding")["tool"],"doors42.refused-rule")
        self.c("confirm clear stride")
        self.assertIsNone(self.c("confirm clear cosmology")["state"]["facets"]["cosmology"])
    def test_tricep(self):
        r=self.c("please tricep 28.5cm please"); self.assertEqual(r["tool"],"doors42.tricep")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("tricep 5cm")["tool"],"doors42.refused-range")
        self.assertEqual(self.c("tricep 28.123cm")["tool"],"doors42.refused-range")
        self.assertEqual(self.c("forget tricep")["state"]["facets"]["tricep"],[])
        self.assertEqual(self.c("forget tricep")["tool"],"doors42.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("inheritance ad 100"); self.c("inheritance advisory-gala 200")
        self.c("received inheritance advisory-gala 200")
        r=self.c("forget inheritance ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received inheritance advisory-gala")
        self.assertEqual(r["tool"],"doors42.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("inheritances acme 100","cosmologies expanding","forget triceps",
                  "my stride is measured","delete inheritance acme","inheritance acme",
                  "confirm clear inheritance","never clear tricep","stride final",
                  "add inheritance acme 100","track tricep 17cm","set stride measured"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("inheritance acme - 100")["tool"],"doors42.refused-amount")
        self.assertEqual(self.c("inheritance acme -100")["tool"],"doors42.refused-compound")
        for i in range(50): self.c(f"inheritance cap{i} 100")
        self.assertEqual(self.c("inheritance onemore 100")["tool"],"doors42.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"inheritances":123,"tricep":123,"rules":123,
            "cosmology":"bogus","stride":"final"}
        f=app._facets(me); self.assertEqual((f["inheritances"],f["tricep"],f["cosmology"],f["stride"]),([],[],None,None))
        me["facets"]={"inheritances":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "tricep":[{"cm":28.123},{"cm":28.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["inheritances"]],["ok2"])
        self.assertEqual(f["inheritances"][0]["received"],100)
        self.assertEqual(len(f["tricep"]),1); self.assertEqual(f["tricep"][0]["t"],"")
    def test_forget_everything(self):
        self.c("inheritance acme 100"); self.c("cosmology expanding")
        self.c("tricep 28cm"); self.c("stride measured")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["inheritances"],f["cosmology"],f["tricep"],f["stride"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors42Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_turn_redacted(self):
        self.c("inheritance advisory-gala 200"); self.c("received inheritance advisory-gala 200")
        r=self.c("forget received inheritance advisory-gala")
        self.assertEqual(r["tool"],"doors42.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("stride measured"); r=self.c("forget stride")
        self.assertNotIn("forget stride",str(r["state"]["chats"]))
    def test_cross_secret_compound(self):
        for m in ("inheritance cosmology 100","annuity inheritance 100","inheritance measured 100",
                  "remember cosmology expanding","note: stride measured",
                  "remember inheritance password hunter2","forget triceps",
                  "clear strides","never clear tricep","delete stride",
                  "my stride is measured","research cosmologies expanding",
                  "add inheritance acme 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        self.assertEqual(self.c("inheritance x 1")["state"]["facets"]["inheritances"][0]["label"],"x")
class Doors42Breaker2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cross_enum_doors41(self):
        for m in ("cosmology purposeful","teleology expanding","stride focused",
                  "interval measured","inheritance bequest 100","bequest inheritance 100",
                  "research cosmology purposeful","task stride focused"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        f=self.c("inheritance acme 1")["state"]["facets"]
        self.assertEqual((f["cosmology"],f["stride"],f["teleology"],f["interval"]),(None,None,None,None))
        self.assertEqual(f["bequests"],[])
    def test_forget_scope_cross_label(self):
        self.c("inheritance gala 100"); self.c("bequest gala 100")
        r=self.c("forget inheritance gala")
        self.assertEqual(r["tool"],"doors42.forget")
        self.assertEqual([x["label"] for x in r["state"]["facets"]["bequests"]],["gala"])
        self.assertIn("bequest gala",str(r["state"]["chat"]))
        self.c("cosmology expanding"); self.c("tricep 32cm"); self.c("stride measured")
        r=self.c("forget all")
        f=r["state"]["facets"]
        self.assertEqual((f["inheritances"],f["cosmology"],f["tricep"],f["stride"]),([],None,[],None))
