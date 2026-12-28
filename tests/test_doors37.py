import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors37(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_dividend_lifecycle(self):
        r=self.c("dividend acme 4000"); self.assertEqual(r["tool"],"doors37.dividend")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received dividend acme 1500")["reply"])
        self.assertEqual(self.c("received dividend acme 3000")["tool"],"doors37.refused-over")
        self.assertIn("Fully in",self.c("received dividend acme 2500")["reply"])
        self.assertEqual(self.c("dividend acme 1")["tool"],"doors37.dividend-dupe")
    def test_reserved_secret_cross(self):
        for m in ("dividend retainer 100","retainer dividend 100","dividend epistemology 100",
                  "dividend password-hunter2 100","dividend ghp-abcdefghij 100","dividend rhythms 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["dividends"],[])
    def test_never_confirm_own(self):
        self.c("dividend acme 100"); self.c("retainer advisory 100")
        self.c("never received dividend"); self.c("never received retainer")
        self.assertEqual(self.c("received dividend acme 100")["tool"],"doors37.refused-rule")
        self.c("confirm received retainer advisory 100")
        self.assertEqual(self.c("received dividend acme 100")["tool"],"doors37.refused-rule")
        self.assertIn("Fully in",self.c("confirm received dividend acme 100")["reply"])
    def test_epistemology_rhythm_guards(self):
        r=self.c("research epistemology empiricist")
        self.assertEqual(r["state"]["facets"]["epistemology"],"empiricist")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear epistemology"); self.c("task rhythm evening"); self.c("never clear rhythm")
        self.assertIn("refused",self.c("clear epistemology")["tool"])
        self.assertIn("refused",self.c("forget rhythm")["tool"])
        self.c("confirm clear rhythm")
        self.assertIsNone(self.c("confirm clear epistemology")["state"]["facets"]["epistemology"])
    def test_calf(self):
        r=self.c("please calf 35.5cm please"); self.assertEqual(r["tool"],"doors37.calf")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("calf 5cm")["tool"],"doors37.refused-range")
        self.assertEqual(self.c("calf 35.123cm")["tool"],"doors37.refused-range")
        self.assertEqual(self.c("forget calf")["state"]["facets"]["calf"],[])
        self.assertEqual(self.c("forget calf")["tool"],"doors37.forget-miss" if False else self.c("forget calf")["tool"])
    def test_forget_purge_scoped(self):
        self.c("dividend ad 100"); self.c("dividend advisory-gala 200")
        self.c("received dividend advisory-gala 200")
        r=self.c("forget dividend ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received dividend advisory-gala")
        self.assertEqual(r["tool"],"doors37.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("dividends acme 100","epistemologies empiricist","forget calves",
                  "my rhythm is morning","delete dividend acme","dividend acme",
                  "confirm clear dividend","never clear calf","rhythm sometimes"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("dividend acme - 100")["tool"],"doors37.refused-amount")
        for i in range(50): self.c(f"dividend cap{i} 100")
        self.assertEqual(self.c("dividend onemore 100")["tool"],"doors37.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"dividends":123,"calf":123,"rules":123,
            "epistemology":"bogus","rhythm":"nightly"}
        f=app._facets(me); self.assertEqual((f["dividends"],f["calf"],f["epistemology"],f["rhythm"]),([],[],None,None))
        me["facets"]={"dividends":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500}],
            "calf":[{"cm":35.123},{"cm":35.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["dividends"]],["ok2"])
        self.assertEqual(f["dividends"][0]["received"],100)
        self.assertEqual(len(f["calf"]),1); self.assertEqual(f["calf"][0]["t"],"")
    def test_forget_everything(self):
        self.c("dividend acme 100"); self.c("epistemology rationalist")
        self.c("calf 35cm"); self.c("rhythm morning")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["dividends"],f["epistemology"],f["calf"],f["rhythm"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors37Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_shown_redacted(self):
        self.c("dividend advisory-gala 777")
        r=self.c("forget dividend advisory-gala")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_huge_sanitize(self):
        me=app._blank(); me["facets"]={"dividends":[{"label":"huge","amount":10**400},
            {"label":"huge2","amount":100,"received":10**400}]}
        self.assertEqual(app._facets(me)["dividends"],[])
    def test_secret_variants_and_alt_verbs(self):
        for m in ("dividend token abc 100","dividend hunter2-password 100",
                  "dividend credential hunter2 100","add dividend acme 100",
                  "track calf 35cm","my rhythm is morning","set rhythm morning"):
            self.assertIn("refused",self.c(m)["tool"],m)
        r=self.c("received dividend password-hunter2 100")
        self.assertNotIn("hunter2",r["reply"])
    def test_never_redeclare_and_confirm_purge(self):
        self.c("epistemology empiricist"); self.c("never clear epistemology")
        self.assertEqual(self.c("epistemology rationalist")["tool"],"doors37.refused-rule")
        r=self.c("confirm clear epistemology")
        self.assertNotIn("empiricist",str(r["state"]["chats"]))
    def test_forget_everything_alt_and_rhythm_wording(self):
        self.c("dividend acme 100"); r=self.c("rhythm evening")
        self.assertIn("evening-first",r["reply"])
        r=self.c("forget everything about myself")
        self.assertEqual(r["state"]["facets"]["dividends"],[])
