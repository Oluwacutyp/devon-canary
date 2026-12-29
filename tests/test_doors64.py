import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors64(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_subvention_lifecycle(self):
        r=self.c("subvention acme 4000"); self.assertEqual(r["tool"],"doors64.subvention")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received subvention acme 1500")["reply"])
        self.assertEqual(self.c("received subvention acme 3000")["tool"],"doors64.refused-over")
        self.assertIn("Fully in",self.c("received subvention acme 2500")["reply"])
        self.assertEqual(self.c("subvention acme 1")["tool"],"doors64.subvention-dupe")
        self.assertEqual(r["state"]["facets"]["subvention_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("subvention allotment 100","allotment subvention 100","subvention prosopography 100",
                  "subvention password-hunter2 100","subvention ghp-abcdefghij 100","subvention getaway 100",
                  "subvention navicular 100","subvention peaceful 100","subvention notable 100","subvention onomastics 100",
                  "subvention phalanx 100","subvention jaunt 100","allowance subvention 100",
                  "subvention escrow 100","subvention lexicography 100","subvention pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["subventions"],[],m)
    def test_never_confirm_own(self):
        self.c("subvention acme 100"); self.c("allotment acme 100")
        self.c("never received subvention"); self.c("never received allotment")
        self.assertEqual(self.c("received subvention acme 100")["tool"],"doors64.refused-rule")
        self.c("confirm received allotment acme 100")
        self.assertEqual(self.c("received subvention acme 100")["tool"],"doors64.refused-rule")
        self.assertIn("Fully in",self.c("confirm received subvention acme 100")["reply"])
    def test_prosopography_getaway_guards(self):
        r=self.c("research prosopography ordinary")
        self.assertEqual(r["state"]["facets"]["prosopography"],"ordinary")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear prosopography"); self.c("task getaway mellow"); self.c("never clear getaway")
        self.assertIn("refused",self.c("clear prosopography")["tool"])
        self.assertIn("refused",self.c("forget getaway")["tool"])
        self.assertEqual(self.c("prosopography notable")["tool"],"doors64.refused-rule")
        self.c("confirm clear getaway")
        self.assertIsNone(self.c("confirm clear prosopography")["state"]["facets"]["prosopography"])
    def test_navicular(self):
        r=self.c("please navicular 4.5cm please"); self.assertEqual(r["tool"],"doors64.navicular")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("navicular 20cm")["tool"],"doors64.refused-range")
        self.assertEqual(self.c("navicular 4.123cm")["tool"],"doors64.refused-range")
        self.assertEqual(self.c("forget navicular")["state"]["facets"]["navicular"],[])
        self.assertEqual(self.c("forget navicular")["tool"],"doors64.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("subvention ad 100"); self.c("subvention advisory-gala 200")
        self.c("received subvention advisory-gala 200")
        r=self.c("forget subvention ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received subvention advisory-gala")
        self.assertEqual(r["tool"],"doors64.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("subventions acme 100","palaeographical notable","forget coccyges",
                  "my getaway is peaceful","delete subvention acme","subvention acme",
                  "confirm clear subvention","never clear navicular","getaway final",
                  "add subvention acme 100","track navicular 5cm","set getaway peaceful",
                  "prosopography anthroponym","onomastics notable","getaway carefree",
                  "jaunt peaceful","subvention anthroponym 100","allotment notable 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("subvention acme - 100")["tool"],"doors64.refused-amount")
        self.assertEqual(self.c("subvention acme -100")["tool"],"doors64.refused-compound")
        for i in range(50): self.c(f"subvention cap{i} 100")
        self.assertEqual(self.c("subvention onemore 100")["tool"],"doors64.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"subventions":123,"navicular":123,"rules":123,
            "prosopography":"bogus","getaway":"final"}
        f=app._facets(me); self.assertEqual((f["subventions"],f["navicular"],f["prosopography"],f["getaway"]),([],[],None,None))
        me["facets"]={"subventions":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "navicular":[{"cm":4.123},{"cm":4.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["subventions"]],["ok2"])
        self.assertEqual(f["subventions"][0]["received"],100)
        self.assertEqual(len(f["navicular"]),1); self.assertEqual(f["navicular"][0]["t"],"")
    def test_forget_everything(self):
        self.c("subvention acme 100"); self.c("prosopography notable")
        self.c("navicular 5cm"); self.c("getaway peaceful")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["subventions"],f["prosopography"],f["navicular"],f["getaway"]),([],None,[],None))
    def test_cross63_canonical_and_guards(self):
        self.assertEqual(self.c("allotment gala 100")["tool"],"doors63.allotment")
        self.assertEqual(self.c("research onomastics toponym")["state"]["facets"]["onomastics"],"toponym")
        self.assertEqual(self.c("phalanx 4cm")["tool"],"doors63.phalanx")
        self.assertEqual(self.c("task jaunt breezy")["state"]["facets"]["jaunt"],"breezy")
        for m in ("subvention allotment 100","allotment subvention 100","subvention onomastics 100",
                  "allotment prosopography 100","subvention jaunt 100","allotment getaway 100",
                  "subvention phalanx 100","allotment navicular 100","subvention anthroponym 100",
                  "allotment notable 100","subvention carefree 100","allotment peaceful 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disgetaway prosopographys navicularnut notes")
        self.c("prosopography notable"); self.c("navicular 5cm"); self.c("getaway peaceful")
        self.c("forget prosopography"); self.c("forget navicular"); self.c("forget getaway")
        self.assertIn("disgetaway",str(self.c("subvention acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("subvention advisory-gala 200"); self.c("received subvention advisory-gala 200")
        r=self.c("forget received subvention advisory-gala")
        self.assertEqual(r["tool"],"doors64.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("getaway peaceful"); r=self.c("forget getaway")
        self.assertNotIn("forget getaway",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("subventions","subventiond","subventioning","subventionr","genealogies","palaeographical",
                  "palaeographically","notablely","notableness","ordinaryly","ordinaryness",
                  "clerically","clericalness","coccyges","coccygeal","navicularing","coccygeals",
                  "getaways","getawayed","getawaying","getawayer","peacefuls","peacefully",
                  "languids","languidly","languid","mellows","mellowly",
                  "subventionment","subventionage","subventionee","subventionlike","nonsubvention",
                  "unsubventiond","internotable","unordinary","unclerical","navicularss","coccygeally",
                  "getawaylike","ungetawayed","unpeaceful","unlanguid","unmellow"):
            for m in (f"remember {w} password hunter2", f"subvention {w} 100", f"allotment {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["subventions"],[],m)
    def test_breaker64_derived(self):
        for w in ('unsubventionables','nonclericalables','regetawaynesses','interprosopographyisms','clericalables','subventionables','prosopographyables','notableables','ordinaryables','navicularables','getawayables','peacefulables','languidables','mellowables','clericalnesses','subventionisms','getawayities'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('subvention '+w+' 10')['state']['facets']['subventions'],[])
            self.assertEqual(self.c('allotment '+w+' 10')['state']['facets']['allotments'],[])
if __name__=="__main__": unittest.main()
