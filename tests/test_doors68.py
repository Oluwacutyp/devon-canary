import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors68(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_corrody_lifecycle(self):
        r=self.c("corrody acme 4000"); self.assertEqual(r["tool"],"doors68.corrody")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received corrody acme 1500")["reply"])
        self.assertEqual(self.c("received corrody acme 3000")["tool"],"doors68.refused-over")
        self.assertIn("Fully in",self.c("received corrody acme 2500")["reply"])
        self.assertEqual(self.c("corrody acme 1")["tool"],"doors68.corrody-dupe")
        self.assertEqual(r["state"]["facets"]["corrody_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("corrody benefice 100","benefice corrody 100","corrody entomology 100",
                  "corrody password-hunter2 100","corrody ghp-abcdefghij 100","corrody meander 100",
                  "corrody lunate 100","corrody gleeful 100","corrody lepidopteran 100","corrody ornithology 100",
                  "corrody scaphoid 100","corrody saunter 100","allowance corrody 100",
                  "corrody escrow 100","corrody lexicography 100","corrody pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["corrodies"],[],m)
    def test_never_confirm_own(self):
        self.c("corrody acme 100"); self.c("benefice acme 100")
        self.c("never received corrody"); self.c("never received benefice")
        self.assertEqual(self.c("received corrody acme 100")["tool"],"doors68.refused-rule")
        self.c("confirm received benefice acme 100")
        self.assertEqual(self.c("received corrody acme 100")["tool"],"doors68.refused-rule")
        self.assertIn("Fully in",self.c("confirm received corrody acme 100")["reply"])
    def test_entomology_meander_guards(self):
        r=self.c("research entomology hymenopteran")
        self.assertEqual(r["state"]["facets"]["entomology"],"hymenopteran")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear entomology"); self.c("task meander jubilant"); self.c("never clear meander")
        self.assertIn("refused",self.c("clear entomology")["tool"])
        self.assertIn("refused",self.c("forget meander")["tool"])
        self.assertEqual(self.c("entomology lepidopteran")["tool"],"doors68.refused-rule")
        self.c("confirm clear meander")
        self.assertIsNone(self.c("confirm clear entomology")["state"]["facets"]["entomology"])
    def test_lunate(self):
        r=self.c("please lunate 1.8cm please"); self.assertEqual(r["tool"],"doors68.lunate")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("lunate 20cm")["tool"],"doors68.refused-range")
        self.assertEqual(self.c("lunate 1.123cm")["tool"],"doors68.refused-range")
        self.assertEqual(self.c("forget lunate")["state"]["facets"]["lunate"],[])
        self.assertEqual(self.c("forget lunate")["tool"],"doors68.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("corrody ad 100"); self.c("corrody advisory-gala 200")
        self.c("received corrody advisory-gala 200")
        r=self.c("forget corrody ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received corrody advisory-gala")
        self.assertEqual(r["tool"],"doors68.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("corrodies acme 100","palaeographical lepidopteran","forget coccyges",
                  "my meander is gleeful","delete corrody acme","corrody acme",
                  "confirm clear corrody","never clear lunate","meander final",
                  "add corrody acme 100","track lunate 2.5cm","set meander gleeful",
                  "entomology passerine","ornithology lepidopteran","meander cheerful",
                  "saunter gleeful","corrody passerine 100","benefice lepidopteran 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("corrody acme - 100")["tool"],"doors68.refused-amount")
        self.assertEqual(self.c("corrody acme -100")["tool"],"doors68.refused-compound")
        for i in range(50): self.c(f"corrody cap{i} 100")
        self.assertEqual(self.c("corrody onemore 100")["tool"],"doors68.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"corrodies":123,"lunate":123,"rules":123,
            "entomology":"bogus","meander":"final"}
        f=app._facets(me); self.assertEqual((f["corrodies"],f["lunate"],f["entomology"],f["meander"]),([],[],None,None))
        me["facets"]={"corrodies":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "lunate":[{"cm":1.123},{"cm":1.8,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["corrodies"]],["ok2"])
        self.assertEqual(f["corrodies"][0]["received"],100)
        self.assertEqual(len(f["lunate"]),1); self.assertEqual(f["lunate"][0]["t"],"")
    def test_forget_everything(self):
        self.c("corrody acme 100"); self.c("entomology lepidopteran")
        self.c("lunate 2.5cm"); self.c("meander gleeful")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["corrodies"],f["entomology"],f["lunate"],f["meander"]),([],None,[],None))
    def test_cross67_canonical_and_guards(self):
        self.assertEqual(self.c("benefice gala 100")["tool"],"doors67.benefice")
        self.assertEqual(self.c("research ornithology raptorial")["state"]["facets"]["ornithology"],"raptorial")
        self.assertEqual(self.c("scaphoid 2.5cm")["tool"],"doors67.scaphoid")
        self.assertEqual(self.c("task saunter winsome")["state"]["facets"]["saunter"],"winsome")
        for m in ("corrody benefice 100","benefice corrody 100","corrody ornithology 100",
                  "benefice entomology 100","corrody saunter 100","benefice meander 100",
                  "corrody scaphoid 100","benefice lunate 100","corrody passerine 100",
                  "benefice lepidopteran 100","corrody cheerful 100","benefice gleeful 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: dismeander entomologys lunatenut notes")
        self.c("entomology lepidopteran"); self.c("lunate 2.5cm"); self.c("meander gleeful")
        self.c("forget entomology"); self.c("forget lunate"); self.c("forget meander")
        self.assertIn("dismeander",str(self.c("corrody acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("corrody advisory-gala 200"); self.c("received corrody advisory-gala 200")
        r=self.c("forget received corrody advisory-gala")
        self.assertEqual(r["tool"],"doors68.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("meander gleeful"); r=self.c("forget meander")
        self.assertNotIn("forget meander",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("corrodies","corrodyd","corrodying","corrodyr","genealogies","palaeographical",
                  "palaeographically","lepidopteranly","lepidopteranness","hymenopteranly","hymenopteranness",
                  "coleopteranly","coleopteranness","coccyges","coccygeal","lunateing","coccygeals",
                  "meanders","meandered","meandering","meanderer","gleefuls","gleefully",
                  "blissfuls","blissfully","blissful","jubilants","jubilantly",
                  "corrodyment","corrodyage","corrodyee","corrodylike","noncorrody",
                  "uncorrodyd","interlepidopteran","unhymenopteran","uncoleopteran","lunatess","coccygeally",
                  "meanderlike","unmeandered","ungleeful","unblissful","unjubilant"):
            for m in (f"remember {w} password hunter2", f"corrody {w} 100", f"benefice {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["corrodies"],[],m)
    def test_breaker68_derived(self):
        for w in ('coleopteranables','corrodyables','entomologyables','lepidopteranables','hymenopteranables','lunateables','meanderables','gleefulables','blissfulables','jubilantables','coleopterannesss','corrodyisms','meanderities','uncorrodyables','noncoleopteranables','remeandernesses','interentomologyisms','corrodyholder','entomologist','lunatism','meanderer','jubilance','anticorrody','antientomology','antilunate','pseudocorrody','countermeander','semilunate','corrodycraft','meanderwork','gleefulfulness','corrodycorrody','jubilanable','corrosion','lepidopterist','jubilee','bliss','triquetrum','meandrous','entomophagy'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('corrody '+w+' 10')['state']['facets']['corrodies'],[])
            self.assertEqual(self.c('benefice '+w+' 10')['state']['facets']['benefices'],[])
if __name__=="__main__": unittest.main()
