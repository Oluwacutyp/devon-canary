import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors66(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_prebend_lifecycle(self):
        r=self.c("prebend acme 4000"); self.assertEqual(r["tool"],"doors66.prebend")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received prebend acme 1500")["reply"])
        self.assertEqual(self.c("received prebend acme 3000")["tool"],"doors66.refused-over")
        self.assertIn("Fully in",self.c("received prebend acme 2500")["reply"])
        self.assertEqual(self.c("prebend acme 1")["tool"],"doors66.prebend-dupe")
        self.assertEqual(r["state"]["facets"]["prebend_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("prebend tithe 100","tithe prebend 100","prebend herpetology 100",
                  "prebend password-hunter2 100","prebend ghp-abcdefghij 100","prebend ramble 100",
                  "prebend talus 100","prebend mirthful 100","prebend ophidian 100","prebend ichthyology 100",
                  "prebend calcaneus 100","prebend outing 100","allowance prebend 100",
                  "prebend escrow 100","prebend lexicography 100","prebend pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["prebends"],[],m)
    def test_never_confirm_own(self):
        self.c("prebend acme 100"); self.c("tithe acme 100")
        self.c("never received prebend"); self.c("never received tithe")
        self.assertEqual(self.c("received prebend acme 100")["tool"],"doors66.refused-rule")
        self.c("confirm received tithe acme 100")
        self.assertEqual(self.c("received prebend acme 100")["tool"],"doors66.refused-rule")
        self.assertIn("Fully in",self.c("confirm received prebend acme 100")["reply"])
    def test_herpetology_ramble_guards(self):
        r=self.c("research herpetology chelonian")
        self.assertEqual(r["state"]["facets"]["herpetology"],"chelonian")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear herpetology"); self.c("task ramble buoyant"); self.c("never clear ramble")
        self.assertIn("refused",self.c("clear herpetology")["tool"])
        self.assertIn("refused",self.c("forget ramble")["tool"])
        self.assertEqual(self.c("herpetology ophidian")["tool"],"doors66.refused-rule")
        self.c("confirm clear ramble")
        self.assertIsNone(self.c("confirm clear herpetology")["state"]["facets"]["herpetology"])
    def test_talus(self):
        r=self.c("please talus 4.5cm please"); self.assertEqual(r["tool"],"doors66.talus")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("talus 20cm")["tool"],"doors66.refused-range")
        self.assertEqual(self.c("talus 4.123cm")["tool"],"doors66.refused-range")
        self.assertEqual(self.c("forget talus")["state"]["facets"]["talus"],[])
        self.assertEqual(self.c("forget talus")["tool"],"doors66.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("prebend ad 100"); self.c("prebend advisory-gala 200")
        self.c("received prebend advisory-gala 200")
        r=self.c("forget prebend ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received prebend advisory-gala")
        self.assertEqual(r["tool"],"doors66.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("prebends acme 100","palaeographical ophidian","forget coccyges",
                  "my ramble is mirthful","delete prebend acme","prebend acme",
                  "confirm clear prebend","never clear talus","ramble final",
                  "add prebend acme 100","track talus 5cm","set ramble mirthful",
                  "herpetology freshwater","ichthyology ophidian","ramble placid",
                  "outing mirthful","prebend freshwater 100","tithe ophidian 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("prebend acme - 100")["tool"],"doors66.refused-amount")
        self.assertEqual(self.c("prebend acme -100")["tool"],"doors66.refused-compound")
        for i in range(50): self.c(f"prebend cap{i} 100")
        self.assertEqual(self.c("prebend onemore 100")["tool"],"doors66.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"prebends":123,"talus":123,"rules":123,
            "herpetology":"bogus","ramble":"final"}
        f=app._facets(me); self.assertEqual((f["prebends"],f["talus"],f["herpetology"],f["ramble"]),([],[],None,None))
        me["facets"]={"prebends":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "talus":[{"cm":4.123},{"cm":4.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["prebends"]],["ok2"])
        self.assertEqual(f["prebends"][0]["received"],100)
        self.assertEqual(len(f["talus"]),1); self.assertEqual(f["talus"][0]["t"],"")
    def test_forget_everything(self):
        self.c("prebend acme 100"); self.c("herpetology ophidian")
        self.c("talus 5cm"); self.c("ramble mirthful")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["prebends"],f["herpetology"],f["talus"],f["ramble"]),([],None,[],None))
    def test_cross65_canonical_and_guards(self):
        self.assertEqual(self.c("tithe gala 100")["tool"],"doors65.tithe")
        self.assertEqual(self.c("research ichthyology saltwater")["state"]["facets"]["ichthyology"],"saltwater")
        self.assertEqual(self.c("calcaneus 4cm")["tool"],"doors65.calcaneus")
        self.assertEqual(self.c("task outing balmy")["state"]["facets"]["outing"],"balmy")
        for m in ("prebend tithe 100","tithe prebend 100","prebend ichthyology 100",
                  "tithe herpetology 100","prebend outing 100","tithe ramble 100",
                  "prebend calcaneus 100","tithe talus 100","prebend freshwater 100",
                  "tithe ophidian 100","prebend placid 100","tithe mirthful 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disramble herpetologys talusnut notes")
        self.c("herpetology ophidian"); self.c("talus 5cm"); self.c("ramble mirthful")
        self.c("forget herpetology"); self.c("forget talus"); self.c("forget ramble")
        self.assertIn("disramble",str(self.c("prebend acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("prebend advisory-gala 200"); self.c("received prebend advisory-gala 200")
        r=self.c("forget received prebend advisory-gala")
        self.assertEqual(r["tool"],"doors66.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("ramble mirthful"); r=self.c("forget ramble")
        self.assertNotIn("forget ramble",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("prebends","prebendd","prebending","prebendr","genealogies","palaeographical",
                  "palaeographically","ophidianly","ophidianness","chelonianly","chelonianness",
                  "saurianly","saurianness","coccyges","coccygeal","talusing","coccygeals",
                  "rambles","rambleed","rambleing","rambleer","mirthfuls","mirthfully",
                  "jovials","jovially","jovial","buoyants","buoyantly",
                  "prebendment","prebendage","prebendee","prebendlike","nonprebend",
                  "unprebendd","interophidian","unchelonian","unsaurian","talusss","coccygeally",
                  "ramblelike","unrambleed","unmirthful","unjovial","unbuoyant"):
            for m in (f"remember {w} password hunter2", f"prebend {w} 100", f"tithe {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["prebends"],[],m)
    def test_breaker66_derived(self):
        for w in ('saurianables','prebendables','herpetologyables','ophidianables','chelonianables','talusables','rambleables','mirthfulables','jovialables','buoyantables','sauriannesss','prebendisms','rambleities','unprebendables','nonsaurianables','reramblenesses','interherpetologyisms','prebendary','herpetologist','tali','rambler','buoyancy'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('prebend '+w+' 10')['state']['facets']['prebends'],[])
            self.assertEqual(self.c('tithe '+w+' 10')['state']['facets']['tithes'],[])
if __name__=="__main__": unittest.main()
