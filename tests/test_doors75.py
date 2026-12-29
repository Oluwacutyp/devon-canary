import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors75(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_scutage_lifecycle(self):
        r=self.c("scutage acme 4000"); self.assertEqual(r["tool"],"doors75.scutage")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received scutage acme 1500")["reply"])
        self.assertEqual(self.c("received scutage acme 3000")["tool"],"doors75.refused-over")
        self.assertIn("Fully in",self.c("received scutage acme 2500")["reply"])
        self.assertEqual(self.c("scutage acme 1")["tool"],"doors75.scutage-dupe")
        self.assertEqual(r["state"]["facets"]["scutage_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("scutage danegeld 100","danegeld scutage 100","scutage apiology 100",
                  "scutage password-hunter2 100","scutage ghp-abcdefghij 100","scutage frisk 100",
                  "scutage sesamoid 100","scutage frisky 100","scutage eusocial 100","scutage myrmecology 100",
                  "scutage malleolus 100","scutage prance 100","allowance scutage 100",
                  "scutage escrow 100","scutage lexicography 100","scutage pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["scutages"],[],m)
    def test_never_confirm_own(self):
        self.c("scutage acme 100"); self.c("danegeld acme 100")
        self.c("never received scutage"); self.c("never received danegeld")
        self.assertEqual(self.c("received scutage acme 100")["tool"],"doors75.refused-rule")
        self.c("confirm received danegeld acme 100")
        self.assertEqual(self.c("received scutage acme 100")["tool"],"doors75.refused-rule")
        self.assertIn("Fully in",self.c("confirm received scutage acme 100")["reply"])
    def test_apiology_frisk_guards(self):
        r=self.c("research apiology presocial")
        self.assertEqual(r["state"]["facets"]["apiology"],"presocial")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear apiology"); self.c("task frisk peppy"); self.c("never clear frisk")
        self.assertIn("refused",self.c("clear apiology")["tool"])
        self.assertIn("refused",self.c("forget frisk")["tool"])
        self.assertEqual(self.c("apiology eusocial")["tool"],"doors75.refused-rule")
        self.c("confirm clear frisk")
        self.assertIsNone(self.c("confirm clear apiology")["state"]["facets"]["apiology"])
    def test_sesamoid(self):
        r=self.c("please sesamoid 1.0cm please"); self.assertEqual(r["tool"],"doors75.sesamoid")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("sesamoid 20cm")["tool"],"doors75.refused-range")
        self.assertEqual(self.c("sesamoid 1.123cm")["tool"],"doors75.refused-range")
        self.assertEqual(self.c("forget sesamoid")["state"]["facets"]["sesamoid"],[])
        self.assertEqual(self.c("forget sesamoid")["tool"],"doors75.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("scutage ad 100"); self.c("scutage advisory-gala 200")
        self.c("received scutage advisory-gala 200")
        r=self.c("forget scutage ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received scutage advisory-gala")
        self.assertEqual(r["tool"],"doors75.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("scutages acme 100","palaeographical eusocial","forget coccyges",
                  "my frisk is frisky","delete scutage acme","scutage acme",
                  "confirm clear scutage","never clear sesamoid","frisk final",
                  "add scutage acme 100","track sesamoid 1.5cm","set frisk frisky",
                  "apiology monogynous","myrmecology eusocial","frisk exuberant",
                  "prance frisky","scutage monogynous 100","danegeld eusocial 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("scutage acme - 100")["tool"],"doors75.refused-amount")
        self.assertEqual(self.c("scutage acme -100")["tool"],"doors75.refused-compound")
        for i in range(50): self.c(f"scutage cap{i} 100")
        self.assertEqual(self.c("scutage onemore 100")["tool"],"doors75.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"scutages":123,"sesamoid":123,"rules":123,
            "apiology":"bogus","frisk":"final"}
        f=app._facets(me); self.assertEqual((f["scutages"],f["sesamoid"],f["apiology"],f["frisk"]),([],[],None,None))
        me["facets"]={"scutages":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "sesamoid":[{"cm":1.123},{"cm":1.0,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["scutages"]],["ok2"])
        self.assertEqual(f["scutages"][0]["received"],100)
        self.assertEqual(len(f["sesamoid"]),1); self.assertEqual(f["sesamoid"][0]["t"],"")
    def test_forget_everything(self):
        self.c("scutage acme 100"); self.c("apiology eusocial")
        self.c("sesamoid 1.5cm"); self.c("frisk frisky")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["scutages"],f["apiology"],f["sesamoid"],f["frisk"]),([],None,[],None))
    def test_cross74_canonical_and_guards(self):
        self.assertEqual(self.c("danegeld gala 100")["tool"],"doors74.danegeld")
        self.assertEqual(self.c("research myrmecology polygynous")["state"]["facets"]["myrmecology"],"polygynous")
        self.assertEqual(self.c("malleolus 1.9cm")["tool"],"doors74.malleolus")
        self.assertEqual(self.c("task prance zestful")["state"]["facets"]["prance"],"zestful")
        for m in ("scutage danegeld 100","danegeld scutage 100","scutage myrmecology 100",
                  "danegeld apiology 100","scutage prance 100","danegeld frisk 100",
                  "scutage malleolus 100","danegeld sesamoid 100","scutage monogynous 100",
                  "danegeld eusocial 100","scutage exuberant 100","danegeld frisky 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disfrisk apiologys sesamoidnut notes")
        self.c("apiology eusocial"); self.c("sesamoid 1.5cm"); self.c("frisk frisky")
        self.c("forget apiology"); self.c("forget sesamoid"); self.c("forget frisk")
        self.assertIn("disfrisk",str(self.c("scutage acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("scutage advisory-gala 200"); self.c("received scutage advisory-gala 200")
        r=self.c("forget received scutage advisory-gala")
        self.assertEqual(r["tool"],"doors75.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("frisk frisky"); r=self.c("forget frisk")
        self.assertNotIn("forget frisk",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("scutages","scutaged","scutaging","scutager","apiologies","apiologist","apiological",
                  "eusocially","presocially","subsocially","sesamoids","sesamoidal","frisks","frisked",
                  "frisking","frisker","friskily","rollickingly","peppily","peppiness","scutageable",
                  "unscutage","interapiology","unsesamoid","unfrisk","antiscutage","pseudoapiology"):
            for m in (f"remember {w} password hunter2", f"scutage {w} 100", f"danegeld {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["scutages"],[],m)
    def test_breaker75_derived(self):
        for w in ('scutageables','apiologyables','eusocialables','sesamoidables','friskables','friskyables','rollickingables','peppyables','scutagenesss','scutageisms','friskities','unscutageables','nonapiologyables','refrisknesses','scutageholder','apiologist','sesamoidism','frisker','peppiness','antiscutage','antiapiology','antisesamoid','pseudoscutage','counterfrisk','semisesamoid','scutagecraft','friskwork','friskyfulness','scutagescutage','friskable','eusocially','friskily','sesamoidal','frisking','apiophagy','aeroscutage','astroapiology','biosesamoid','chemofrisk','scutagegate','apiologypunk','sesamoidcore','friskscape','friskyverse','danegeldable'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('scutage '+w+' 10')['state']['facets']['scutages'],[])
            self.assertEqual(self.c('danegeld '+w+' 10')['state']['facets']['danegelds'],[])
if __name__=="__main__": unittest.main()
