import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors63(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_allotment_lifecycle(self):
        r=self.c("allotment acme 4000"); self.assertEqual(r["tool"],"doors63.allotment")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received allotment acme 1500")["reply"])
        self.assertEqual(self.c("received allotment acme 3000")["tool"],"doors63.refused-over")
        self.assertIn("Fully in",self.c("received allotment acme 2500")["reply"])
        self.assertEqual(self.c("allotment acme 1")["tool"],"doors63.allotment-dupe")
        self.assertEqual(r["state"]["facets"]["allotment_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("allotment disbursement 100","disbursement allotment 100","allotment onomastics 100",
                  "allotment password-hunter2 100","allotment ghp-abcdefghij 100","allotment jaunt 100",
                  "allotment phalanx 100","allotment carefree 100","allotment anthroponym 100","allotment codicology 100",
                  "allotment metatarsal 100","allotment excursion 100","allowance allotment 100",
                  "allotment escrow 100","allotment lexicography 100","allotment pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["allotments"],[],m)
    def test_never_confirm_own(self):
        self.c("allotment acme 100"); self.c("disbursement acme 100")
        self.c("never received allotment"); self.c("never received disbursement")
        self.assertEqual(self.c("received allotment acme 100")["tool"],"doors63.refused-rule")
        self.c("confirm received disbursement acme 100")
        self.assertEqual(self.c("received allotment acme 100")["tool"],"doors63.refused-rule")
        self.assertIn("Fully in",self.c("confirm received allotment acme 100")["reply"])
    def test_onomastics_jaunt_guards(self):
        r=self.c("research onomastics toponym")
        self.assertEqual(r["state"]["facets"]["onomastics"],"toponym")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear onomastics"); self.c("task jaunt breezy"); self.c("never clear jaunt")
        self.assertIn("refused",self.c("clear onomastics")["tool"])
        self.assertIn("refused",self.c("forget jaunt")["tool"])
        self.assertEqual(self.c("onomastics anthroponym")["tool"],"doors63.refused-rule")
        self.c("confirm clear jaunt")
        self.assertIsNone(self.c("confirm clear onomastics")["state"]["facets"]["onomastics"])
    def test_phalanx(self):
        r=self.c("please phalanx 4.5cm please"); self.assertEqual(r["tool"],"doors63.phalanx")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("phalanx 20cm")["tool"],"doors63.refused-range")
        self.assertEqual(self.c("phalanx 4.123cm")["tool"],"doors63.refused-range")
        self.assertEqual(self.c("forget phalanx")["state"]["facets"]["phalanx"],[])
        self.assertEqual(self.c("forget phalanx")["tool"],"doors63.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("allotment ad 100"); self.c("allotment advisory-gala 200")
        self.c("received allotment advisory-gala 200")
        r=self.c("forget allotment ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received allotment advisory-gala")
        self.assertEqual(r["tool"],"doors63.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("allotments acme 100","palaeographical anthroponym","forget coccyges",
                  "my jaunt is carefree","delete allotment acme","allotment acme",
                  "confirm clear allotment","never clear phalanx","jaunt final",
                  "add allotment acme 100","track phalanx 5cm","set jaunt carefree",
                  "onomastics parchment","codicology anthroponym","jaunt scenic",
                  "excursion carefree","allotment parchment 100","disbursement anthroponym 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("allotment acme - 100")["tool"],"doors63.refused-amount")
        self.assertEqual(self.c("allotment acme -100")["tool"],"doors63.refused-compound")
        for i in range(50): self.c(f"allotment cap{i} 100")
        self.assertEqual(self.c("allotment onemore 100")["tool"],"doors63.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"allotments":123,"phalanx":123,"rules":123,
            "onomastics":"bogus","jaunt":"final"}
        f=app._facets(me); self.assertEqual((f["allotments"],f["phalanx"],f["onomastics"],f["jaunt"]),([],[],None,None))
        me["facets"]={"allotments":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "phalanx":[{"cm":4.123},{"cm":4.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["allotments"]],["ok2"])
        self.assertEqual(f["allotments"][0]["received"],100)
        self.assertEqual(len(f["phalanx"]),1); self.assertEqual(f["phalanx"][0]["t"],"")
    def test_forget_everything(self):
        self.c("allotment acme 100"); self.c("onomastics anthroponym")
        self.c("phalanx 5cm"); self.c("jaunt carefree")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["allotments"],f["onomastics"],f["phalanx"],f["jaunt"]),([],None,[],None))
    def test_cross62_canonical_and_guards(self):
        self.assertEqual(self.c("disbursement gala 100")["tool"],"doors62.disbursement")
        self.assertEqual(self.c("research codicology vellum")["state"]["facets"]["codicology"],"vellum")
        self.assertEqual(self.c("metatarsal 7cm")["tool"],"doors62.metatarsal")
        self.assertEqual(self.c("task excursion coastal")["state"]["facets"]["excursion"],"coastal")
        for m in ("allotment disbursement 100","disbursement allotment 100","allotment codicology 100",
                  "disbursement onomastics 100","allotment excursion 100","disbursement jaunt 100",
                  "allotment metatarsal 100","disbursement phalanx 100","allotment parchment 100",
                  "disbursement anthroponym 100","allotment scenic 100","disbursement carefree 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disjaunt onomasticss phalanxnut notes")
        self.c("onomastics anthroponym"); self.c("phalanx 5cm"); self.c("jaunt carefree")
        self.c("forget onomastics"); self.c("forget phalanx"); self.c("forget jaunt")
        self.assertIn("disjaunt",str(self.c("allotment acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("allotment advisory-gala 200"); self.c("received allotment advisory-gala 200")
        r=self.c("forget received allotment advisory-gala")
        self.assertEqual(r["tool"],"doors63.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("jaunt carefree"); r=self.c("forget jaunt")
        self.assertNotIn("forget jaunt",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("allotments","allotmentd","allotmenting","allotmentr","genealogies","palaeographical",
                  "palaeographically","anthroponymly","anthroponymness","toponymly","toponymness",
                  "hydronymly","hydronymness","coccyges","coccygeal","phalanxing","coccygeals",
                  "jaunts","jaunted","jaunting","jaunter","carefrees","carefreely",
                  "whimsicals","whimsically","whimsical","breezys","breezyly",
                  "allotmentment","allotmentage","allotmentee","allotmentlike","nonallotment",
                  "unallotmentd","interanthroponym","untoponym","unhydronym","phalanxss","coccygeally",
                  "jauntlike","unjaunted","uncarefree","unwhimsical","unbreezy"):
            for m in (f"remember {w} password hunter2", f"allotment {w} 100", f"disbursement {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["allotments"],[],m)
    def test_breaker63_derived(self):
        for w in ('allotmentic','allotmentical','allotmentically','onomasticsic','onomasticsical','onomasticsically','anthroponymical','anthroponymically','toponymical'):
            for m in (f"remember {w} password hunter2", f"allotment {w} 100", f"disbursement {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["allotments"],[],m)
if __name__=="__main__": unittest.main()
