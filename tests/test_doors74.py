import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors74(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_danegeld_lifecycle(self):
        r=self.c("danegeld acme 4000"); self.assertEqual(r["tool"],"doors74.danegeld")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received danegeld acme 1500")["reply"])
        self.assertEqual(self.c("received danegeld acme 3000")["tool"],"doors74.refused-over")
        self.assertIn("Fully in",self.c("received danegeld acme 2500")["reply"])
        self.assertEqual(self.c("danegeld acme 1")["tool"],"doors74.danegeld-dupe")
        self.assertEqual(r["state"]["facets"]["danegeld_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("danegeld tallage 100","tallage danegeld 100","danegeld myrmecology 100",
                  "danegeld password-hunter2 100","danegeld ghp-abcdefghij 100","danegeld prance 100",
                  "danegeld malleolus 100","danegeld exuberant 100","danegeld monogynous 100","danegeld pteridology 100",
                  "danegeld trapezium 100","danegeld cavort 100","allowance danegeld 100",
                  "danegeld escrow 100","danegeld lexicography 100","danegeld pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["danegelds"],[],m)
    def test_never_confirm_own(self):
        self.c("danegeld acme 100"); self.c("tallage acme 100")
        self.c("never received danegeld"); self.c("never received tallage")
        self.assertEqual(self.c("received danegeld acme 100")["tool"],"doors74.refused-rule")
        self.c("confirm received tallage acme 100")
        self.assertEqual(self.c("received danegeld acme 100")["tool"],"doors74.refused-rule")
        self.assertIn("Fully in",self.c("confirm received danegeld acme 100")["reply"])
    def test_myrmecology_prance_guards(self):
        r=self.c("research myrmecology polygynous")
        self.assertEqual(r["state"]["facets"]["myrmecology"],"polygynous")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear myrmecology"); self.c("task prance zestful"); self.c("never clear prance")
        self.assertIn("refused",self.c("clear myrmecology")["tool"])
        self.assertIn("refused",self.c("forget prance")["tool"])
        self.assertEqual(self.c("myrmecology monogynous")["tool"],"doors74.refused-rule")
        self.c("confirm clear prance")
        self.assertIsNone(self.c("confirm clear myrmecology")["state"]["facets"]["myrmecology"])
    def test_malleolus(self):
        r=self.c("please malleolus 1.9cm please"); self.assertEqual(r["tool"],"doors74.malleolus")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("malleolus 20cm")["tool"],"doors74.refused-range")
        self.assertEqual(self.c("malleolus 1.123cm")["tool"],"doors74.refused-range")
        self.assertEqual(self.c("forget malleolus")["state"]["facets"]["malleolus"],[])
        self.assertEqual(self.c("forget malleolus")["tool"],"doors74.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("danegeld ad 100"); self.c("danegeld advisory-gala 200")
        self.c("received danegeld advisory-gala 200")
        r=self.c("forget danegeld ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received danegeld advisory-gala")
        self.assertEqual(r["tool"],"doors74.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("danegelds acme 100","palaeographical monogynous","forget coccyges",
                  "my prance is exuberant","delete danegeld acme","danegeld acme",
                  "confirm clear danegeld","never clear malleolus","prance final",
                  "add danegeld acme 100","track malleolus 2.4cm","set prance exuberant",
                  "myrmecology leptosporangiate","pteridology monogynous","prance ecstatic",
                  "cavort exuberant","danegeld leptosporangiate 100","tallage monogynous 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("danegeld acme - 100")["tool"],"doors74.refused-amount")
        self.assertEqual(self.c("danegeld acme -100")["tool"],"doors74.refused-compound")
        for i in range(50): self.c(f"danegeld cap{i} 100")
        self.assertEqual(self.c("danegeld onemore 100")["tool"],"doors74.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"danegelds":123,"malleolus":123,"rules":123,
            "myrmecology":"bogus","prance":"final"}
        f=app._facets(me); self.assertEqual((f["danegelds"],f["malleolus"],f["myrmecology"],f["prance"]),([],[],None,None))
        me["facets"]={"danegelds":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "malleolus":[{"cm":1.123},{"cm":1.9,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["danegelds"]],["ok2"])
        self.assertEqual(f["danegelds"][0]["received"],100)
        self.assertEqual(len(f["malleolus"]),1); self.assertEqual(f["malleolus"][0]["t"],"")
    def test_forget_everything(self):
        self.c("danegeld acme 100"); self.c("myrmecology monogynous")
        self.c("malleolus 2.4cm"); self.c("prance exuberant")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["danegelds"],f["myrmecology"],f["malleolus"],f["prance"]),([],None,[],None))
    def test_cross73_canonical_and_guards(self):
        self.assertEqual(self.c("tallage gala 100")["tool"],"doors73.tallage")
        self.assertEqual(self.c("research pteridology eusporangiate")["state"]["facets"]["pteridology"],"eusporangiate")
        self.assertEqual(self.c("trapezium 2.2cm")["tool"],"doors73.trapezium")
        self.assertEqual(self.c("task cavort triumphant")["state"]["facets"]["cavort"],"triumphant")
        for m in ("danegeld tallage 100","tallage danegeld 100","danegeld pteridology 100",
                  "tallage myrmecology 100","danegeld cavort 100","tallage prance 100",
                  "danegeld trapezium 100","tallage malleolus 100","danegeld leptosporangiate 100",
                  "tallage monogynous 100","danegeld ecstatic 100","tallage exuberant 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disprance myrmecologys malleolusnut notes")
        self.c("myrmecology monogynous"); self.c("malleolus 2.4cm"); self.c("prance exuberant")
        self.c("forget myrmecology"); self.c("forget malleolus"); self.c("forget prance")
        self.assertIn("disprance",str(self.c("danegeld acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("danegeld advisory-gala 200"); self.c("received danegeld advisory-gala 200")
        r=self.c("forget received danegeld advisory-gala")
        self.assertEqual(r["tool"],"doors74.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("prance exuberant"); r=self.c("forget prance")
        self.assertNotIn("forget prance",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("danegelds","danegeldd","danegelding","danegeldr","genealogies","palaeographical",
                  "palaeographically","monogynously","monogynousness","polygynously","polygynousness",
                  "oligogynously","oligogynousness","coccyges","coccygeal","malleolusing","coccygeals",
                  "prances","pranceed","pranceing","pranceer","exuberants","exuberantly",
                  "chirpys","chirpyly","chirpy","zestfuls","zestfully",
                  "danegeldment","danegeldage","danegeldee","danegeldlike","nondanegeld",
                  "undanegeldd","intermonogynous","unpolygynous","unoligogynous","malleolusss","coccygeally",
                  "prancelike","unpranceed","unexuberant","unchirpy","unzestful"):
            for m in (f"remember {w} password hunter2", f"danegeld {w} 100", f"tallage {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["danegelds"],[],m)
    def test_breaker74_derived(self):
        for w in ('oligogynousables','danegeldables','myrmecologyables','monogynousables','polygynousables','malleolusables','pranceables','exuberantables','chirpyables','zestfulables','oligogynousnesss','danegeldisms','pranceities','undanegeldables','nonoligogynousables','reprancenesses','intermyrmecologyisms','danegeldholder','myrmecologist','malleolusism','pranceer','zestfulness','antidanegeld','antimyrmecology','antimalleolus','pseudodanegeld','counterprance','semimalleolus','danegeldcraft','prancework','exuberantfulness','danegelddanegeld','pranceable','danegeldr','monogynously','exuberantally','chirpyly','malleolar','pranceing','myrmecophagy','aerodanegeld','astromyrmecology','biomalleolus','chemoprance','danegeldgate','myrmecologypunk','malleoluscore','prancescape','exuberantverse','tallagable'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('danegeld '+w+' 10')['state']['facets']['danegelds'],[])
            self.assertEqual(self.c('tallage '+w+' 10')['state']['facets']['tallages'],[])
if __name__=="__main__": unittest.main()
