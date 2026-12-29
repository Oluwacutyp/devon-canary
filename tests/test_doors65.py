import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors65(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_tithe_lifecycle(self):
        r=self.c("tithe acme 4000"); self.assertEqual(r["tool"],"doors65.tithe")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received tithe acme 1500")["reply"])
        self.assertEqual(self.c("received tithe acme 3000")["tool"],"doors65.refused-over")
        self.assertIn("Fully in",self.c("received tithe acme 2500")["reply"])
        self.assertEqual(self.c("tithe acme 1")["tool"],"doors65.tithe-dupe")
        self.assertEqual(r["state"]["facets"]["tithe_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("tithe subvention 100","subvention tithe 100","tithe ichthyology 100",
                  "tithe password-hunter2 100","tithe ghp-abcdefghij 100","tithe outing 100",
                  "tithe calcaneus 100","tithe placid 100","tithe freshwater 100","tithe prosopography 100",
                  "tithe navicular 100","tithe getaway 100","allowance tithe 100",
                  "tithe escrow 100","tithe lexicography 100","tithe pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["tithes"],[],m)
    def test_never_confirm_own(self):
        self.c("tithe acme 100"); self.c("subvention acme 100")
        self.c("never received tithe"); self.c("never received subvention")
        self.assertEqual(self.c("received tithe acme 100")["tool"],"doors65.refused-rule")
        self.c("confirm received subvention acme 100")
        self.assertEqual(self.c("received tithe acme 100")["tool"],"doors65.refused-rule")
        self.assertIn("Fully in",self.c("confirm received tithe acme 100")["reply"])
    def test_ichthyology_outing_guards(self):
        r=self.c("research ichthyology saltwater")
        self.assertEqual(r["state"]["facets"]["ichthyology"],"saltwater")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear ichthyology"); self.c("task outing balmy"); self.c("never clear outing")
        self.assertIn("refused",self.c("clear ichthyology")["tool"])
        self.assertIn("refused",self.c("forget outing")["tool"])
        self.assertEqual(self.c("ichthyology freshwater")["tool"],"doors65.refused-rule")
        self.c("confirm clear outing")
        self.assertIsNone(self.c("confirm clear ichthyology")["state"]["facets"]["ichthyology"])
    def test_calcaneus(self):
        r=self.c("please calcaneus 4.5cm please"); self.assertEqual(r["tool"],"doors65.calcaneus")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("calcaneus 20cm")["tool"],"doors65.refused-range")
        self.assertEqual(self.c("calcaneus 4.123cm")["tool"],"doors65.refused-range")
        self.assertEqual(self.c("forget calcaneus")["state"]["facets"]["calcaneus"],[])
        self.assertEqual(self.c("forget calcaneus")["tool"],"doors65.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("tithe ad 100"); self.c("tithe advisory-gala 200")
        self.c("received tithe advisory-gala 200")
        r=self.c("forget tithe ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received tithe advisory-gala")
        self.assertEqual(r["tool"],"doors65.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("tithes acme 100","palaeographical freshwater","forget coccyges",
                  "my outing is placid","delete tithe acme","tithe acme",
                  "confirm clear tithe","never clear calcaneus","outing final",
                  "add tithe acme 100","track calcaneus 5cm","set outing placid",
                  "ichthyology notable","prosopography freshwater","outing peaceful",
                  "getaway placid","tithe notable 100","subvention freshwater 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("tithe acme - 100")["tool"],"doors65.refused-amount")
        self.assertEqual(self.c("tithe acme -100")["tool"],"doors65.refused-compound")
        for i in range(50): self.c(f"tithe cap{i} 100")
        self.assertEqual(self.c("tithe onemore 100")["tool"],"doors65.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"tithes":123,"calcaneus":123,"rules":123,
            "ichthyology":"bogus","outing":"final"}
        f=app._facets(me); self.assertEqual((f["tithes"],f["calcaneus"],f["ichthyology"],f["outing"]),([],[],None,None))
        me["facets"]={"tithes":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "calcaneus":[{"cm":4.123},{"cm":4.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["tithes"]],["ok2"])
        self.assertEqual(f["tithes"][0]["received"],100)
        self.assertEqual(len(f["calcaneus"]),1); self.assertEqual(f["calcaneus"][0]["t"],"")
    def test_forget_everything(self):
        self.c("tithe acme 100"); self.c("ichthyology freshwater")
        self.c("calcaneus 5cm"); self.c("outing placid")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["tithes"],f["ichthyology"],f["calcaneus"],f["outing"]),([],None,[],None))
    def test_cross64_canonical_and_guards(self):
        self.assertEqual(self.c("subvention gala 100")["tool"],"doors64.subvention")
        self.assertEqual(self.c("research prosopography ordinary")["state"]["facets"]["prosopography"],"ordinary")
        self.assertEqual(self.c("navicular 4cm")["tool"],"doors64.navicular")
        self.assertEqual(self.c("task getaway mellow")["state"]["facets"]["getaway"],"mellow")
        for m in ("tithe subvention 100","subvention tithe 100","tithe prosopography 100",
                  "subvention ichthyology 100","tithe getaway 100","subvention outing 100",
                  "tithe navicular 100","subvention calcaneus 100","tithe notable 100",
                  "subvention freshwater 100","tithe peaceful 100","subvention placid 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disouting ichthyologys calcaneusnut notes")
        self.c("ichthyology freshwater"); self.c("calcaneus 5cm"); self.c("outing placid")
        self.c("forget ichthyology"); self.c("forget calcaneus"); self.c("forget outing")
        self.assertIn("disouting",str(self.c("tithe acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("tithe advisory-gala 200"); self.c("received tithe advisory-gala 200")
        r=self.c("forget received tithe advisory-gala")
        self.assertEqual(r["tool"],"doors65.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("outing placid"); r=self.c("forget outing")
        self.assertNotIn("forget outing",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("tithes","tithed","titheing","tither","genealogies","palaeographical",
                  "palaeographically","freshwaterly","freshwaterness","saltwaterly","saltwaterness",
                  "brackishly","brackishness","coccyges","coccygeal","calcaneusing","coccygeals",
                  "outings","outinged","outinging","outinger","placids","placidly",
                  "halcyons","halcyonly","halcyon","balmys","balmyly",
                  "tithement","titheage","titheee","tithelike","nontithe",
                  "untithed","interfreshwater","unsaltwater","unbrackish","calcaneusss","coccygeally",
                  "outinglike","unoutinged","unplacid","unhalcyon","unbalmy"):
            for m in (f"remember {w} password hunter2", f"tithe {w} 100", f"subvention {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["tithes"],[],m)
    def test_breaker65_derived(self):
        for w in ('brackishables','titheables','ichthyologyables','freshwaterables','saltwaterables','calcaneusables','outingables','placidables','halcyonables','balmyables','brackishnesses','titheisms','outingities','untitheables','nonbrackishables','reoutingnesses','interichthyologyisms','untithelike','posttithe','tithings','balmiical','ichthyologable','infracalcaneus','calcaneocuboid','implacid','ununtithelike','postprebalmyhood','ununplacid','nonnonbalmy','reuntithe','ununplacided','reuntitheing'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('tithe '+w+' 10')['state']['facets']['tithes'],[])
            self.assertEqual(self.c('subvention '+w+' 10')['state']['facets']['subventions'],[])
if __name__=="__main__": unittest.main()
