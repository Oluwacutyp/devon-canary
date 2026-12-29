import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors77(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_burgage_lifecycle(self):
        r=self.c("burgage acme 4000"); self.assertEqual(r["tool"],"doors77.burgage")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received burgage acme 1500")["reply"])
        self.assertEqual(self.c("received burgage acme 3000")["tool"],"doors77.refused-over")
        self.assertIn("Fully in",self.c("received burgage acme 2500")["reply"])
        self.assertEqual(self.c("burgage acme 1")["tool"],"doors77.burgage-dupe")
        self.assertEqual(r["state"]["facets"]["burgage_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("burgage carucage 100","carucage burgage 100","burgage hepaticology 100",
                  "burgage password-hunter2 100","burgage ghp-abcdefghij 100","burgage stroll 100",
                  "burgage coracoid 100","burgage aimless 100","burgage thalloid 100","burgage dendrology 100",
                  "burgage styloid 100","burgage capriole 100","allowance burgage 100",
                  "burgage escrow 100","burgage lexicography 100","burgage pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["burgages"],[],m)
    def test_never_confirm_own(self):
        self.c("burgage acme 100"); self.c("carucage acme 100")
        self.c("never received burgage"); self.c("never received carucage")
        self.assertEqual(self.c("received burgage acme 100")["tool"],"doors77.refused-rule")
        self.c("confirm received carucage acme 100")
        self.assertEqual(self.c("received burgage acme 100")["tool"],"doors77.refused-rule")
        self.assertIn("Fully in",self.c("confirm received burgage acme 100")["reply"])
    def test_hepaticology_stroll_guards(self):
        r=self.c("research hepaticology squamulose")
        self.assertEqual(r["state"]["facets"]["hepaticology"],"squamulose")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear hepaticology"); self.c("task stroll itinerant"); self.c("never clear stroll")
        self.assertIn("refused",self.c("clear hepaticology")["tool"])
        self.assertIn("refused",self.c("forget stroll")["tool"])
        self.assertEqual(self.c("hepaticology thalloid")["tool"],"doors77.refused-rule")
        self.c("confirm clear stroll")
        self.assertIsNone(self.c("confirm clear hepaticology")["state"]["facets"]["hepaticology"])
    def test_coracoid(self):
        r=self.c("please coracoid 4.5cm please"); self.assertEqual(r["tool"],"doors77.coracoid")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("coracoid 20cm")["tool"],"doors77.refused-range")
        self.assertEqual(self.c("coracoid 2.123cm")["tool"],"doors77.refused-range")
        self.assertEqual(self.c("forget coracoid")["state"]["facets"]["coracoid"],[])
        self.assertEqual(self.c("forget coracoid")["tool"],"doors77.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("burgage ad 100"); self.c("burgage advisory-gala 200")
        self.c("received burgage advisory-gala 200")
        r=self.c("forget burgage ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received burgage advisory-gala")
        self.assertEqual(r["tool"],"doors77.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("burgages acme 100","palaeographical thalloid","forget coccyges",
                  "my stroll is aimless","delete burgage acme","burgage acme",
                  "confirm clear burgage","never clear coracoid","stroll final",
                  "add burgage acme 100","track coracoid 4.5cm","set stroll aimless",
                  "hepaticology coniferous","dendrology thalloid","stroll chipper",
                  "capriole aimless","burgage coniferous 100","carucage thalloid 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("burgage acme - 100")["tool"],"doors77.refused-amount")
        self.assertEqual(self.c("burgage acme -100")["tool"],"doors77.refused-compound")
        for i in range(50): self.c(f"burgage cap{i} 100")
        self.assertEqual(self.c("burgage onemore 100")["tool"],"doors77.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"burgages":123,"coracoid":123,"rules":123,
            "hepaticology":"bogus","stroll":"final"}
        f=app._facets(me); self.assertEqual((f["burgages"],f["coracoid"],f["hepaticology"],f["stroll"]),([],[],None,None))
        me["facets"]={"burgages":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "coracoid":[{"cm":2.123},{"cm":4.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["burgages"]],["ok2"])
        self.assertEqual(f["burgages"][0]["received"],100)
        self.assertEqual(len(f["coracoid"]),1); self.assertEqual(f["coracoid"][0]["t"],"")
    def test_forget_everything(self):
        self.c("burgage acme 100"); self.c("hepaticology thalloid")
        self.c("coracoid 4.5cm"); self.c("stroll aimless")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["burgages"],f["hepaticology"],f["coracoid"],f["stroll"]),([],None,[],None))
    def test_cross76_canonical_and_guards(self):
        self.assertEqual(self.c("carucage gala 100")["tool"],"doors76.carucage")
        self.assertEqual(self.c("research dendrology deciduous")["state"]["facets"]["dendrology"],"deciduous")
        self.assertEqual(self.c("styloid 2.5cm")["tool"],"doors76.styloid")
        self.assertEqual(self.c("task capriole sportive")["state"]["facets"]["capriole"],"sportive")
        for m in ("burgage carucage 100","carucage burgage 100","burgage dendrology 100",
                  "carucage hepaticology 100","burgage capriole 100","carucage stroll 100",
                  "burgage styloid 100","carucage coracoid 100","burgage coniferous 100",
                  "carucage thalloid 100","burgage chipper 100","carucage aimless 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disstroll hepaticologys coracoidnut notes")
        self.c("hepaticology thalloid"); self.c("coracoid 4.5cm"); self.c("stroll aimless")
        self.c("forget hepaticology"); self.c("forget coracoid"); self.c("forget stroll")
        self.assertIn("disstroll",str(self.c("burgage acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("burgage advisory-gala 200"); self.c("received burgage advisory-gala 200")
        r=self.c("forget received burgage advisory-gala")
        self.assertEqual(r["tool"],"doors77.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("stroll aimless"); r=self.c("forget stroll")
        self.assertNotIn("forget stroll",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("burgages","burgaged","burgaging","burgager","hepaticologies","hepaticologist","hepaticological",
                  "thalloidly","squamulosely","leprosely","coracoids","coracoidal","strolls","strolled",
                  "strolling","stroller","aimlessly","dawdlingly","itinerantly","itinerantness","burgageable",
                  "unburgage","interhepaticology","uncoracoid","unstroll","antiburgage","pseudohepaticology"):
            for m in (f"remember {w} password hunter2", f"burgage {w} 100", f"carucage {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["burgages"],[],m)
    def test_breaker77_derived(self):
        for w in ('burgageables','hepaticologyables','thalloidables','coracoidables','strollables','aimlessables','dawdlingables','itinerantables','burgagenesss','burgageisms','strollities','unburgageables','nonhepaticologyables','restrollnesses','burgageholder','hepaticologist','coracoidism','stroller','itinerantness','antiburgage','antihepaticology','anticoracoid','pseudoburgage','counterstroll','semicoracoid','burgagecraft','strollwork','aimlessfulness','burgagecarucage','strollable','thalloidly','aimlessly','coracoidal','strolling','hepaticophagy','aeroburgage','astrohepaticology','biocoracoid','chemostroll','burgagegate','hepaticologypunk','coracoidcore','strollscape','aimlessverse','carucageable'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('burgage '+w+' 10')['state']['facets']['burgages'],[])
            self.assertEqual(self.c('carucage '+w+' 10')['state']['facets']['carucages'],[])
if __name__=="__main__": unittest.main()
