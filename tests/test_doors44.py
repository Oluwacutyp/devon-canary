import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors44(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_subsidy_lifecycle(self):
        r=self.c("subsidy acme 4000"); self.assertEqual(r["tool"],"doors44.subsidy")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received subsidy acme 1500")["reply"])
        self.assertEqual(self.c("received subsidy acme 3000")["tool"],"doors44.refused-over")
        self.assertIn("Fully in",self.c("received subsidy acme 2500")["reply"])
        self.assertEqual(self.c("subsidy acme 1")["tool"],"doors44.subsidy-dupe")
        self.assertEqual(r["state"]["facets"]["subsidy_expected_total"],4000)
    def test_reserved_secret_cross(self):
        for m in ("subsidy gratuity 100","gratuity subsidy 100","subsidy semiotics 100",
                  "subsidy password-hunter2 100","subsidy ghp-abcdefghij 100","subsidy paces 100",
                  "subsidy shoulder 100","subsidy swift 100","subsidy denotative 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["subsidies"],[])
    def test_never_confirm_own(self):
        self.c("subsidy acme 100"); self.c("gratuity advisory 100")
        self.c("never received subsidy"); self.c("never received gratuity")
        self.assertEqual(self.c("received subsidy acme 100")["tool"],"doors44.refused-rule")
        self.c("confirm received gratuity advisory 100")
        self.assertEqual(self.c("received subsidy acme 100")["tool"],"doors44.refused-rule")
        self.assertIn("Fully in",self.c("confirm received subsidy acme 100")["reply"])
    def test_semiotics_pace_guards(self):
        r=self.c("research semiotics connotative")
        self.assertEqual(r["state"]["facets"]["semiotics"],"connotative")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear semiotics"); self.c("task pace leisurely"); self.c("never clear pace")
        self.assertIn("refused",self.c("clear semiotics")["tool"])
        self.assertIn("refused",self.c("forget pace")["tool"])
        self.assertEqual(self.c("semiotics denotative")["tool"],"doors44.refused-rule")
        self.c("confirm clear pace")
        self.assertIsNone(self.c("confirm clear semiotics")["state"]["facets"]["semiotics"])
    def test_shoulder(self):
        r=self.c("please shoulder 38.5cm please"); self.assertEqual(r["tool"],"doors44.shoulder")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("shoulder 5cm")["tool"],"doors44.refused-range")
        self.assertEqual(self.c("shoulder 38.123cm")["tool"],"doors44.refused-range")
        self.assertEqual(self.c("forget shoulder")["state"]["facets"]["shoulder"],[])
        self.assertEqual(self.c("forget shoulder")["tool"],"doors44.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("subsidy ad 100"); self.c("subsidy advisory-gala 200")
        self.c("received subsidy advisory-gala 200")
        r=self.c("forget subsidy ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received subsidy advisory-gala")
        self.assertEqual(r["tool"],"doors44.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("subsidies acme 100","semiotic denotative","forget shoulders",
                  "my pace is swift","delete subsidy acme","subsidy acme",
                  "confirm clear subsidy","never clear shoulder","pace final",
                  "add subsidy acme 100","track shoulder 42cm","set pace swift"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("subsidy acme - 100")["tool"],"doors44.refused-amount")
        self.assertEqual(self.c("subsidy acme -100")["tool"],"doors44.refused-compound")
        for i in range(50): self.c(f"subsidy cap{i} 100")
        self.assertEqual(self.c("subsidy onemore 100")["tool"],"doors44.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"subsidies":123,"shoulder":123,"rules":123,
            "semiotics":"bogus","pace":"final"}
        f=app._facets(me); self.assertEqual((f["subsidies"],f["shoulder"],f["semiotics"],f["pace"]),([],[],None,None))
        me["facets"]={"subsidies":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "shoulder":[{"cm":38.123},{"cm":38.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["subsidies"]],["ok2"])
        self.assertEqual(f["subsidies"][0]["received"],100)
        self.assertEqual(len(f["shoulder"]),1); self.assertEqual(f["shoulder"][0]["t"],"")
    def test_forget_everything(self):
        self.c("subsidy acme 100"); self.c("semiotics denotative")
        self.c("shoulder 38cm"); self.c("pace swift")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["subsidies"],f["semiotics"],f["shoulder"],f["pace"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors44Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_turn_redacted(self):
        self.c("subsidy advisory-gala 200"); self.c("received subsidy advisory-gala 200")
        r=self.c("forget received subsidy advisory-gala")
        self.assertEqual(r["tool"],"doors44.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("pace swift"); r=self.c("forget pace")
        self.assertNotIn("forget pace",str(r["state"]["chats"]))
    def test_cross_secret_compound(self):
        for m in ("subsidy semiotics 100","annuity subsidy 100","subsidy swift 100",
                  "remember semiotics denotative","note: pace swift",
                  "remember subsidy password hunter2","forget shoulders",
                  "clear paces","never clear shoulder","delete pace",
                  "my pace is swift","research semiotic denotative",
                  "add subsidy acme 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        self.assertEqual(self.c("subsidy x 1")["state"]["facets"]["subsidies"][0]["label"],"x")
class Doors44Breaker2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cross_enum_doors43(self):
        for m in ("semiotics purposeful","linguistics denotative","pace focused",
                  "momentum swift","subsidy gratuity 100","gratuity subsidy 100",
                  "research semiotics purposeful","task pace focused"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        f=self.c("subsidy acme 1")["state"]["facets"]
        self.assertEqual((f["semiotics"],f["pace"],f["linguistics"],f["momentum"]),(None,None,None,None))
        self.assertEqual(f["gratuities"],[])
    def test_forget_scope_cross_label(self):
        self.c("subsidy gala 100"); self.c("gratuity gala 100")
        r=self.c("forget subsidy gala")
        self.assertEqual(r["tool"],"doors44.forget")
        self.assertEqual([x["label"] for x in r["state"]["facets"]["gratuities"]],["gala"])
        self.assertIn("gratuity gala",str(r["state"]["chat"]))
        self.c("semiotics denotative"); self.c("shoulder 42cm"); self.c("pace swift")
        r=self.c("forget all")
        f=r["state"]["facets"]
        self.assertEqual((f["subsidies"],f["semiotics"],f["shoulder"],f["pace"]),([],None,[],None))
class Doors44BreakerFix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_semiotic_remember_note_secret(self):
        for m in ("remember the semiotic denotative","note the semiotic denotative",
                  "remember a semiotic denotative","remember that the semiotic denotative",
                  "remember the semiotic password hunter2","note the semiotic password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"])
    def test_paces_irregular_plural(self):
        for m in ("paces swift","my paces is swift","clear paces","delete paces",
                  "remember paces swift","note paces swift","never clear paces",
                  "subsidy paces 100","forget paces"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["subsidies"],[])
            self.assertIsNone(r["state"]["facets"]["pace"])
class Doors44BreakerFix2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_pace_purge_word_boundary(self):
        self.c("my workspace is tidy"); self.c("subsidy pacesetter 100")
        self.c("pace swift"); r=self.c("forget pace")
        self.assertIn("workspace",str(r["state"]["chat"]))
        self.assertIn("pacesetter",str(r["state"]["chat"]))
        self.assertNotIn("pace swift",str(r["state"]["chat"]))
        self.c("remember that i love space stations"); self.c("pace leisurely")
        r=self.c("clear pace")
        self.assertIn("space stations",str(r["state"]["chat"]))
        self.assertIsNone(r["state"]["facets"]["pace"])
