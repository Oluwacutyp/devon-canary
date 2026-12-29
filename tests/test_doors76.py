import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors76(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_carucage_lifecycle(self):
        r=self.c("carucage acme 4000"); self.assertEqual(r["tool"],"doors76.carucage")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received carucage acme 1500")["reply"])
        self.assertEqual(self.c("received carucage acme 3000")["tool"],"doors76.refused-over")
        self.assertIn("Fully in",self.c("received carucage acme 2500")["reply"])
        self.assertEqual(self.c("carucage acme 1")["tool"],"doors76.carucage-dupe")
        self.assertEqual(r["state"]["facets"]["carucage_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("carucage scutage 100","scutage carucage 100","carucage dendrology 100",
                  "carucage password-hunter2 100","carucage ghp-abcdefghij 100","carucage capriole 100",
                  "carucage styloid 100","carucage chipper 100","carucage coniferous 100","carucage apiology 100",
                  "carucage sesamoid 100","carucage frisk 100","allowance carucage 100",
                  "carucage escrow 100","carucage lexicography 100","carucage pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["carucages"],[],m)
    def test_never_confirm_own(self):
        self.c("carucage acme 100"); self.c("scutage acme 100")
        self.c("never received carucage"); self.c("never received scutage")
        self.assertEqual(self.c("received carucage acme 100")["tool"],"doors76.refused-rule")
        self.c("confirm received scutage acme 100")
        self.assertEqual(self.c("received carucage acme 100")["tool"],"doors76.refused-rule")
        self.assertIn("Fully in",self.c("confirm received carucage acme 100")["reply"])
    def test_dendrology_capriole_guards(self):
        r=self.c("research dendrology deciduous")
        self.assertEqual(r["state"]["facets"]["dendrology"],"deciduous")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear dendrology"); self.c("task capriole sportive"); self.c("never clear capriole")
        self.assertIn("refused",self.c("clear dendrology")["tool"])
        self.assertIn("refused",self.c("forget capriole")["tool"])
        self.assertEqual(self.c("dendrology coniferous")["tool"],"doors76.refused-rule")
        self.c("confirm clear capriole")
        self.assertIsNone(self.c("confirm clear dendrology")["state"]["facets"]["dendrology"])
    def test_styloid(self):
        r=self.c("please styloid 2.5cm please"); self.assertEqual(r["tool"],"doors76.styloid")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("styloid 20cm")["tool"],"doors76.refused-range")
        self.assertEqual(self.c("styloid 2.123cm")["tool"],"doors76.refused-range")
        self.assertEqual(self.c("forget styloid")["state"]["facets"]["styloid"],[])
        self.assertEqual(self.c("forget styloid")["tool"],"doors76.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("carucage ad 100"); self.c("carucage advisory-gala 200")
        self.c("received carucage advisory-gala 200")
        r=self.c("forget carucage ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received carucage advisory-gala")
        self.assertEqual(r["tool"],"doors76.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("carucages acme 100","palaeographical coniferous","forget coccyges",
                  "my capriole is chipper","delete carucage acme","carucage acme",
                  "confirm clear carucage","never clear styloid","capriole final",
                  "add carucage acme 100","track styloid 2.5cm","set capriole chipper",
                  "dendrology eusocial","apiology coniferous","capriole frisky",
                  "frisk chipper","carucage eusocial 100","scutage coniferous 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("carucage acme - 100")["tool"],"doors76.refused-amount")
        self.assertEqual(self.c("carucage acme -100")["tool"],"doors76.refused-compound")
        for i in range(50): self.c(f"carucage cap{i} 100")
        self.assertEqual(self.c("carucage onemore 100")["tool"],"doors76.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"carucages":123,"styloid":123,"rules":123,
            "dendrology":"bogus","capriole":"final"}
        f=app._facets(me); self.assertEqual((f["carucages"],f["styloid"],f["dendrology"],f["capriole"]),([],[],None,None))
        me["facets"]={"carucages":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "styloid":[{"cm":2.123},{"cm":2.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["carucages"]],["ok2"])
        self.assertEqual(f["carucages"][0]["received"],100)
        self.assertEqual(len(f["styloid"]),1); self.assertEqual(f["styloid"][0]["t"],"")
    def test_forget_everything(self):
        self.c("carucage acme 100"); self.c("dendrology coniferous")
        self.c("styloid 2.5cm"); self.c("capriole chipper")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["carucages"],f["dendrology"],f["styloid"],f["capriole"]),([],None,[],None))
    def test_cross75_canonical_and_guards(self):
        self.assertEqual(self.c("scutage gala 100")["tool"],"doors75.scutage")
        self.assertEqual(self.c("research apiology presocial")["state"]["facets"]["apiology"],"presocial")
        self.assertEqual(self.c("sesamoid 1.0cm")["tool"],"doors75.sesamoid")
        self.assertEqual(self.c("task frisk peppy")["state"]["facets"]["frisk"],"peppy")
        for m in ("carucage scutage 100","scutage carucage 100","carucage apiology 100",
                  "scutage dendrology 100","carucage frisk 100","scutage capriole 100",
                  "carucage sesamoid 100","scutage styloid 100","carucage eusocial 100",
                  "scutage coniferous 100","carucage frisky 100","scutage chipper 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: discapriole dendrologys styloidnut notes")
        self.c("dendrology coniferous"); self.c("styloid 2.5cm"); self.c("capriole chipper")
        self.c("forget dendrology"); self.c("forget styloid"); self.c("forget capriole")
        self.assertIn("discapriole",str(self.c("carucage acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("carucage advisory-gala 200"); self.c("received carucage advisory-gala 200")
        r=self.c("forget received carucage advisory-gala")
        self.assertEqual(r["tool"],"doors76.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("capriole chipper"); r=self.c("forget capriole")
        self.assertNotIn("forget capriole",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("carucages","carucaged","carucaging","carucager","dendrologies","dendrologist","dendrological",
                  "coniferously","deciduously","evergreenly","styloids","styloidal","caprioles","caprioleed",
                  "caprioleing","caprioleer","chipperly","larkily","sportively","sportiveness","carucageable",
                  "uncarucage","interdendrology","unstyloid","uncapriole","anticarucage","pseudodendrology"):
            for m in (f"remember {w} password hunter2", f"carucage {w} 100", f"scutage {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["carucages"],[],m)
    def test_breaker76_derived(self):
        for w in ('carucageables','dendrologyables','coniferousables','styloidables','caprioleables','chipperables','larkyables','sportiveables','carucagenesss','carucageisms','caprioleities','uncarucageables','nondendrologyables','recapriolenesses','carucageholder','dendrologist','styloidism','caprioleer','sportiveness','anticarucage','antidendrology','antistyloid','pseudocarucage','countercapriole','semistyloid','carucagecraft','capriolework','chipperfulness','carucagescutage','caprioleable','coniferously','chipperly','styloidal','caprioleing','dendrophagy','aerocarucage','astrodendrology','biostyloid','chemocapriole','carucagegate','dendrologypunk','styloidcore','capriolescape','chipperverse','scutageable'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('carucage '+w+' 10')['state']['facets']['carucages'],[])
            self.assertEqual(self.c('scutage '+w+' 10')['state']['facets']['scutages'],[])
if __name__=="__main__": unittest.main()
