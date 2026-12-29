import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors71(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_socage_lifecycle(self):
        r=self.c("socage acme 4000"); self.assertEqual(r["tool"],"doors71.socage")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received socage acme 1500")["reply"])
        self.assertEqual(self.c("received socage acme 3000")["tool"],"doors71.refused-over")
        self.assertIn("Fully in",self.c("received socage acme 2500")["reply"])
        self.assertEqual(self.c("socage acme 1")["tool"],"doors71.socage-dupe")
        self.assertEqual(r["state"]["facets"]["socage_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("socage pannage 100","pannage socage 100","socage bryology 100",
                  "socage password-hunter2 100","socage ghp-abcdefghij 100","socage gambol 100",
                  "socage pisiform 100","socage jocund 100","socage acrocarpous 100","socage lichenology 100",
                  "socage hamate 100","socage traipse 100","allowance socage 100",
                  "socage escrow 100","socage lexicography 100","socage pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["socages"],[],m)
    def test_never_confirm_own(self):
        self.c("socage acme 100"); self.c("pannage acme 100")
        self.c("never received socage"); self.c("never received pannage")
        self.assertEqual(self.c("received socage acme 100")["tool"],"doors71.refused-rule")
        self.c("confirm received pannage acme 100")
        self.assertEqual(self.c("received socage acme 100")["tool"],"doors71.refused-rule")
        self.assertIn("Fully in",self.c("confirm received socage acme 100")["reply"])
    def test_bryology_gambol_guards(self):
        r=self.c("research bryology pleurocarpous")
        self.assertEqual(r["state"]["facets"]["bryology"],"pleurocarpous")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear bryology"); self.c("task gambol blithesome"); self.c("never clear gambol")
        self.assertIn("refused",self.c("clear bryology")["tool"])
        self.assertIn("refused",self.c("forget gambol")["tool"])
        self.assertEqual(self.c("bryology acrocarpous")["tool"],"doors71.refused-rule")
        self.c("confirm clear gambol")
        self.assertIsNone(self.c("confirm clear bryology")["state"]["facets"]["bryology"])
    def test_pisiform(self):
        r=self.c("please pisiform 0.9cm please"); self.assertEqual(r["tool"],"doors71.pisiform")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("pisiform 20cm")["tool"],"doors71.refused-range")
        self.assertEqual(self.c("pisiform 1.123cm")["tool"],"doors71.refused-range")
        self.assertEqual(self.c("forget pisiform")["state"]["facets"]["pisiform"],[])
        self.assertEqual(self.c("forget pisiform")["tool"],"doors71.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("socage ad 100"); self.c("socage advisory-gala 200")
        self.c("received socage advisory-gala 200")
        r=self.c("forget socage ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received socage advisory-gala")
        self.assertEqual(r["tool"],"doors71.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("socages acme 100","palaeographical acrocarpous","forget coccyges",
                  "my gambol is jocund","delete socage acme","socage acme",
                  "confirm clear socage","never clear pisiform","gambol final",
                  "add socage acme 100","track pisiform 1.5cm","set gambol jocund",
                  "bryology crustose","lichenology acrocarpous","gambol vivacious",
                  "traipse jocund","socage crustose 100","pannage acrocarpous 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("socage acme - 100")["tool"],"doors71.refused-amount")
        self.assertEqual(self.c("socage acme -100")["tool"],"doors71.refused-compound")
        for i in range(50): self.c(f"socage cap{i} 100")
        self.assertEqual(self.c("socage onemore 100")["tool"],"doors71.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"socages":123,"pisiform":123,"rules":123,
            "bryology":"bogus","gambol":"final"}
        f=app._facets(me); self.assertEqual((f["socages"],f["pisiform"],f["bryology"],f["gambol"]),([],[],None,None))
        me["facets"]={"socages":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "pisiform":[{"cm":1.123},{"cm":0.9,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["socages"]],["ok2"])
        self.assertEqual(f["socages"][0]["received"],100)
        self.assertEqual(len(f["pisiform"]),1); self.assertEqual(f["pisiform"][0]["t"],"")
    def test_forget_everything(self):
        self.c("socage acme 100"); self.c("bryology acrocarpous")
        self.c("pisiform 1.5cm"); self.c("gambol jocund")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["socages"],f["bryology"],f["pisiform"],f["gambol"]),([],None,[],None))
    def test_cross70_canonical_and_guards(self):
        self.assertEqual(self.c("pannage gala 100")["tool"],"doors70.pannage")
        self.assertEqual(self.c("research lichenology foliose")["state"]["facets"]["lichenology"],"foliose")
        self.assertEqual(self.c("hamate 2.5cm")["tool"],"doors70.hamate")
        self.assertEqual(self.c("task traipse effervescent")["state"]["facets"]["traipse"],"effervescent")
        for m in ("socage pannage 100","pannage socage 100","socage lichenology 100",
                  "pannage bryology 100","socage traipse 100","pannage gambol 100",
                  "socage hamate 100","pannage pisiform 100","socage crustose 100",
                  "pannage acrocarpous 100","socage vivacious 100","pannage jocund 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disgambol bryologys pisiformnut notes")
        self.c("bryology acrocarpous"); self.c("pisiform 1.5cm"); self.c("gambol jocund")
        self.c("forget bryology"); self.c("forget pisiform"); self.c("forget gambol")
        self.assertIn("disgambol",str(self.c("socage acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("socage advisory-gala 200"); self.c("received socage advisory-gala 200")
        r=self.c("forget received socage advisory-gala")
        self.assertEqual(r["tool"],"doors71.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("gambol jocund"); r=self.c("forget gambol")
        self.assertNotIn("forget gambol",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("socages","socaged","socageing","socager","genealogies","palaeographical",
                  "palaeographically","acrocarpously","acrocarpousness","pleurocarpously","pleurocarpousness",
                  "cladocarpously","cladocarpousness","coccyges","coccygeal","pisiforming","coccygeals",
                  "gambols","gamboled","gamboling","gamboler","jocunds","jocundly",
                  "lightsomes","lightsomely","lightsome","blithesomes","blithesomely",
                  "socagement","socageage","socageee","socagelike","nonsocage",
                  "unsocaged","interacrocarpous","unpleurocarpous","uncladocarpous","pisiformss","coccygeally",
                  "gambollike","ungamboled","unjocund","unlightsome","unblithesome"):
            for m in (f"remember {w} password hunter2", f"socage {w} 100", f"pannage {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["socages"],[],m)
    def test_breaker71_derived(self):
        for w in ('cladocarpousables','socageables','bryologyables','acrocarpousables','pleurocarpousables','pisiformables','gambolables','jocundables','lightsomeables','blithesomeables','cladocarpousnesss','socageisms','gambolities','unsocageables','noncladocarpousables','regambolnesses','interbryologyisms','socageholder','bryologist','pisiformism','gamboler','blithesomeness','antisocage','antibryology','antipisiform','pseudosocage','countergambol','semipisiform','socagecraft','gambolwork','jocundfulness','socagesocage','gambolable','socager','acrocarpously','jocundly','lightsomely','pisiformum','gamboling','bryophagy','aerosocage','astrobryology','biopisiform','chemogambol','socagegate','bryologypunk','pisiformcore','gambolscape','jocundverse','socagable','gamboable'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('socage '+w+' 10')['state']['facets']['socages'],[])
            self.assertEqual(self.c('pannage '+w+' 10')['state']['facets']['pannages'],[])
if __name__=="__main__": unittest.main()
