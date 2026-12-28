import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors43(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_gratuity_lifecycle(self):
        r=self.c("gratuity acme 4000"); self.assertEqual(r["tool"],"doors43.gratuity")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received gratuity acme 1500")["reply"])
        self.assertEqual(self.c("received gratuity acme 3000")["tool"],"doors43.refused-over")
        self.assertIn("Fully in",self.c("received gratuity acme 2500")["reply"])
        self.assertEqual(self.c("gratuity acme 1")["tool"],"doors43.gratuity-dupe")
        self.assertEqual(r["state"]["facets"]["gratuity_expected_total"],4000)
    def test_reserved_secret_cross(self):
        for m in ("gratuity inheritance 100","inheritance gratuity 100","gratuity linguistics 100",
                  "gratuity password-hunter2 100","gratuity ghp-abcdefghij 100","gratuity momentums 100",
                  "gratuity neck 100","gratuity rising 100","gratuity descriptive 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["gratuities"],[])
    def test_never_confirm_own(self):
        self.c("gratuity acme 100"); self.c("bequest advisory 100")
        self.c("never received gratuity"); self.c("never received bequest")
        self.assertEqual(self.c("received gratuity acme 100")["tool"],"doors43.refused-rule")
        self.c("confirm received bequest advisory 100")
        self.assertEqual(self.c("received gratuity acme 100")["tool"],"doors43.refused-rule")
        self.assertIn("Fully in",self.c("confirm received gratuity acme 100")["reply"])
    def test_linguistics_momentum_guards(self):
        r=self.c("research linguistics prescriptive")
        self.assertEqual(r["state"]["facets"]["linguistics"],"prescriptive")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear linguistics"); self.c("task momentum coasting"); self.c("never clear momentum")
        self.assertIn("refused",self.c("clear linguistics")["tool"])
        self.assertIn("refused",self.c("forget momentum")["tool"])
        self.assertEqual(self.c("linguistics descriptive")["tool"],"doors43.refused-rule")
        self.c("confirm clear momentum")
        self.assertIsNone(self.c("confirm clear linguistics")["state"]["facets"]["linguistics"])
    def test_neck(self):
        r=self.c("please neck 28.5cm please"); self.assertEqual(r["tool"],"doors43.neck")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("neck 5cm")["tool"],"doors43.refused-range")
        self.assertEqual(self.c("neck 28.123cm")["tool"],"doors43.refused-range")
        self.assertEqual(self.c("forget neck")["state"]["facets"]["neck"],[])
        self.assertEqual(self.c("forget neck")["tool"],"doors43.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("gratuity ad 100"); self.c("gratuity advisory-gala 200")
        self.c("received gratuity advisory-gala 200")
        r=self.c("forget gratuity ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received gratuity advisory-gala")
        self.assertEqual(r["tool"],"doors43.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("gratuities acme 100","linguistic descriptive","forget necks",
                  "my momentum is rising","delete gratuity acme","gratuity acme",
                  "confirm clear gratuity","never clear neck","momentum final",
                  "add gratuity acme 100","track neck 17cm","set momentum rising"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("gratuity acme - 100")["tool"],"doors43.refused-amount")
        self.assertEqual(self.c("gratuity acme -100")["tool"],"doors43.refused-compound")
        for i in range(50): self.c(f"gratuity cap{i} 100")
        self.assertEqual(self.c("gratuity onemore 100")["tool"],"doors43.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"gratuities":123,"neck":123,"rules":123,
            "linguistics":"bogus","momentum":"final"}
        f=app._facets(me); self.assertEqual((f["gratuities"],f["neck"],f["linguistics"],f["momentum"]),([],[],None,None))
        me["facets"]={"gratuities":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "neck":[{"cm":28.123},{"cm":28.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["gratuities"]],["ok2"])
        self.assertEqual(f["gratuities"][0]["received"],100)
        self.assertEqual(len(f["neck"]),1); self.assertEqual(f["neck"][0]["t"],"")
    def test_forget_everything(self):
        self.c("gratuity acme 100"); self.c("linguistics descriptive")
        self.c("neck 28cm"); self.c("momentum rising")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["gratuities"],f["linguistics"],f["neck"],f["momentum"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors43Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_turn_redacted(self):
        self.c("gratuity advisory-gala 200"); self.c("received gratuity advisory-gala 200")
        r=self.c("forget received gratuity advisory-gala")
        self.assertEqual(r["tool"],"doors43.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("momentum rising"); r=self.c("forget momentum")
        self.assertNotIn("forget momentum",str(r["state"]["chats"]))
    def test_cross_secret_compound(self):
        for m in ("gratuity linguistics 100","annuity gratuity 100","gratuity rising 100",
                  "remember linguistics descriptive","note: momentum rising",
                  "remember gratuity password hunter2","forget necks",
                  "clear momentums","never clear neck","delete momentum",
                  "my momentum is rising","research linguistic descriptive",
                  "add gratuity acme 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        self.assertEqual(self.c("gratuity x 1")["state"]["facets"]["gratuities"][0]["label"],"x")
class Doors43Breaker2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cross_enum_doors41(self):
        for m in ("linguistics purposeful","teleology descriptive","momentum focused",
                  "interval rising","gratuity inheritance 100","inheritance gratuity 100",
                  "research linguistics purposeful","task momentum focused"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        f=self.c("gratuity acme 1")["state"]["facets"]
        self.assertEqual((f["linguistics"],f["momentum"],f["teleology"],f["interval"]),(None,None,None,None))
        self.assertEqual(f["bequests"],[])
    def test_forget_scope_cross_label(self):
        self.c("gratuity gala 100"); self.c("bequest gala 100")
        r=self.c("forget gratuity gala")
        self.assertEqual(r["tool"],"doors43.forget")
        self.assertEqual([x["label"] for x in r["state"]["facets"]["bequests"]],["gala"])
        self.assertIn("bequest gala",str(r["state"]["chat"]))
        self.c("linguistics descriptive"); self.c("neck 32cm"); self.c("momentum rising")
        r=self.c("forget all")
        f=r["state"]["facets"]
        self.assertEqual((f["gratuities"],f["linguistics"],f["neck"],f["momentum"]),([],None,[],None))
class Doors43BreakerFix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_linguistic_remember_note_secret(self):
        for m in ("remember the linguistic descriptive","note the linguistic descriptive",
                  "remember a linguistic descriptive","remember that the linguistic descriptive",
                  "remember the linguistic password hunter2","note the linguistic password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"])
    def test_momenta_irregular_plural(self):
        for m in ("momenta rising","my momenta is rising","clear momenta","delete momenta",
                  "remember momenta rising","note momenta rising","never clear momenta",
                  "gratuity momenta 100","forget momenta"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["gratuities"],[])
            self.assertIsNone(r["state"]["facets"]["momentum"])
