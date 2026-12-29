import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors67(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_benefice_lifecycle(self):
        r=self.c("benefice acme 4000"); self.assertEqual(r["tool"],"doors67.benefice")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received benefice acme 1500")["reply"])
        self.assertEqual(self.c("received benefice acme 3000")["tool"],"doors67.refused-over")
        self.assertIn("Fully in",self.c("received benefice acme 2500")["reply"])
        self.assertEqual(self.c("benefice acme 1")["tool"],"doors67.benefice-dupe")
        self.assertEqual(r["state"]["facets"]["benefice_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("benefice prebend 100","prebend benefice 100","benefice ornithology 100",
                  "benefice password-hunter2 100","benefice ghp-abcdefghij 100","benefice saunter 100",
                  "benefice scaphoid 100","benefice cheerful 100","benefice passerine 100","benefice herpetology 100",
                  "benefice talus 100","benefice ramble 100","allowance benefice 100",
                  "benefice escrow 100","benefice lexicography 100","benefice pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["benefices"],[],m)
    def test_never_confirm_own(self):
        self.c("benefice acme 100"); self.c("prebend acme 100")
        self.c("never received benefice"); self.c("never received prebend")
        self.assertEqual(self.c("received benefice acme 100")["tool"],"doors67.refused-rule")
        self.c("confirm received prebend acme 100")
        self.assertEqual(self.c("received benefice acme 100")["tool"],"doors67.refused-rule")
        self.assertIn("Fully in",self.c("confirm received benefice acme 100")["reply"])
    def test_ornithology_saunter_guards(self):
        r=self.c("research ornithology raptorial")
        self.assertEqual(r["state"]["facets"]["ornithology"],"raptorial")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear ornithology"); self.c("task saunter winsome"); self.c("never clear saunter")
        self.assertIn("refused",self.c("clear ornithology")["tool"])
        self.assertIn("refused",self.c("forget saunter")["tool"])
        self.assertEqual(self.c("ornithology passerine")["tool"],"doors67.refused-rule")
        self.c("confirm clear saunter")
        self.assertIsNone(self.c("confirm clear ornithology")["state"]["facets"]["ornithology"])
    def test_scaphoid(self):
        r=self.c("please scaphoid 2.5cm please"); self.assertEqual(r["tool"],"doors67.scaphoid")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("scaphoid 20cm")["tool"],"doors67.refused-range")
        self.assertEqual(self.c("scaphoid 2.123cm")["tool"],"doors67.refused-range")
        self.assertEqual(self.c("forget scaphoid")["state"]["facets"]["scaphoid"],[])
        self.assertEqual(self.c("forget scaphoid")["tool"],"doors67.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("benefice ad 100"); self.c("benefice advisory-gala 200")
        self.c("received benefice advisory-gala 200")
        r=self.c("forget benefice ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received benefice advisory-gala")
        self.assertEqual(r["tool"],"doors67.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("benefices acme 100","palaeographical passerine","forget coccyges",
                  "my saunter is cheerful","delete benefice acme","benefice acme",
                  "confirm clear benefice","never clear scaphoid","saunter final",
                  "add benefice acme 100","track scaphoid 3cm","set saunter cheerful",
                  "ornithology ophidian","herpetology passerine","saunter mirthful",
                  "ramble cheerful","benefice ophidian 100","prebend passerine 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("benefice acme - 100")["tool"],"doors67.refused-amount")
        self.assertEqual(self.c("benefice acme -100")["tool"],"doors67.refused-compound")
        for i in range(50): self.c(f"benefice cap{i} 100")
        self.assertEqual(self.c("benefice onemore 100")["tool"],"doors67.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"benefices":123,"scaphoid":123,"rules":123,
            "ornithology":"bogus","saunter":"final"}
        f=app._facets(me); self.assertEqual((f["benefices"],f["scaphoid"],f["ornithology"],f["saunter"]),([],[],None,None))
        me["facets"]={"benefices":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "scaphoid":[{"cm":2.123},{"cm":2.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["benefices"]],["ok2"])
        self.assertEqual(f["benefices"][0]["received"],100)
        self.assertEqual(len(f["scaphoid"]),1); self.assertEqual(f["scaphoid"][0]["t"],"")
    def test_forget_everything(self):
        self.c("benefice acme 100"); self.c("ornithology passerine")
        self.c("scaphoid 3cm"); self.c("saunter cheerful")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["benefices"],f["ornithology"],f["scaphoid"],f["saunter"]),([],None,[],None))
    def test_cross66_canonical_and_guards(self):
        self.assertEqual(self.c("prebend gala 100")["tool"],"doors66.prebend")
        self.assertEqual(self.c("research herpetology chelonian")["state"]["facets"]["herpetology"],"chelonian")
        self.assertEqual(self.c("talus 4cm")["tool"],"doors66.talus")
        self.assertEqual(self.c("task ramble buoyant")["state"]["facets"]["ramble"],"buoyant")
        for m in ("benefice prebend 100","prebend benefice 100","benefice herpetology 100",
                  "prebend ornithology 100","benefice ramble 100","prebend saunter 100",
                  "benefice talus 100","prebend scaphoid 100","benefice ophidian 100",
                  "prebend passerine 100","benefice mirthful 100","prebend cheerful 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: dissaunter ornithologys scaphoidnut notes")
        self.c("ornithology passerine"); self.c("scaphoid 3cm"); self.c("saunter cheerful")
        self.c("forget ornithology"); self.c("forget scaphoid"); self.c("forget saunter")
        self.assertIn("dissaunter",str(self.c("benefice acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("benefice advisory-gala 200"); self.c("received benefice advisory-gala 200")
        r=self.c("forget received benefice advisory-gala")
        self.assertEqual(r["tool"],"doors67.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("saunter cheerful"); r=self.c("forget saunter")
        self.assertNotIn("forget saunter",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("benefices","beneficed","beneficeing","beneficer","genealogies","palaeographical",
                  "palaeographically","passerinely","passerineness","raptorially","raptorialness",
                  "galliformly","galliformness","coccyges","coccygeal","scaphoiding","coccygeals",
                  "saunters","sauntered","sauntering","saunterer","cheerfuls","cheerfully",
                  "sprightlys","sprightlyly","sprightly","winsomes","winsomely",
                  "beneficement","beneficeage","beneficeee","beneficelike","nonbenefice",
                  "unbeneficed","interpasserine","unraptorial","ungalliform","scaphoidss","coccygeally",
                  "saunterlike","unsauntered","uncheerful","unsprightly","unwinsome"):
            for m in (f"remember {w} password hunter2", f"benefice {w} 100", f"prebend {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["benefices"],[],m)
    def test_breaker67_derived(self):
        for w in ('galliformables','beneficeables','ornithologyables','passerineables','raptorialables','scaphoidables','saunterables','cheerfulables','sprightlyables','winsomeables','galliformnesss','beneficeisms','saunterities','unbeneficeables','nongalliformables','resaunternesses','interornithologyisms','beneficiary','ornithologist','scapholunate','saunterer','winsomeness'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('benefice '+w+' 10')['state']['facets']['benefices'],[])
            self.assertEqual(self.c('prebend '+w+' 10')['state']['facets']['prebends'],[])
if __name__=="__main__": unittest.main()
