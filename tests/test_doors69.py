import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors69(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_heriot_lifecycle(self):
        r=self.c("heriot acme 4000"); self.assertEqual(r["tool"],"doors69.heriot")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received heriot acme 1500")["reply"])
        self.assertEqual(self.c("received heriot acme 3000")["tool"],"doors69.refused-over")
        self.assertIn("Fully in",self.c("received heriot acme 2500")["reply"])
        self.assertEqual(self.c("heriot acme 1")["tool"],"doors69.heriot-dupe")
        self.assertEqual(r["state"]["facets"]["heriot_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("heriot corrody 100","corrody heriot 100","heriot malacology 100",
                  "heriot password-hunter2 100","heriot ghp-abcdefghij 100","heriot gallivant 100",
                  "heriot capitate 100","heriot merry 100","heriot gastropod 100","heriot entomology 100",
                  "heriot lunate 100","heriot meander 100","allowance heriot 100",
                  "heriot escrow 100","heriot lexicography 100","heriot pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["heriots"],[],m)
    def test_never_confirm_own(self):
        self.c("heriot acme 100"); self.c("corrody acme 100")
        self.c("never received heriot"); self.c("never received corrody")
        self.assertEqual(self.c("received heriot acme 100")["tool"],"doors69.refused-rule")
        self.c("confirm received corrody acme 100")
        self.assertEqual(self.c("received heriot acme 100")["tool"],"doors69.refused-rule")
        self.assertIn("Fully in",self.c("confirm received heriot acme 100")["reply"])
    def test_malacology_gallivant_guards(self):
        r=self.c("research malacology bivalve")
        self.assertEqual(r["state"]["facets"]["malacology"],"bivalve")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear malacology"); self.c("task gallivant frolicsome"); self.c("never clear gallivant")
        self.assertIn("refused",self.c("clear malacology")["tool"])
        self.assertIn("refused",self.c("forget gallivant")["tool"])
        self.assertEqual(self.c("malacology gastropod")["tool"],"doors69.refused-rule")
        self.c("confirm clear gallivant")
        self.assertIsNone(self.c("confirm clear malacology")["state"]["facets"]["malacology"])
    def test_capitate(self):
        r=self.c("please capitate 1.8cm please"); self.assertEqual(r["tool"],"doors69.capitate")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("capitate 20cm")["tool"],"doors69.refused-range")
        self.assertEqual(self.c("capitate 1.123cm")["tool"],"doors69.refused-range")
        self.assertEqual(self.c("forget capitate")["state"]["facets"]["capitate"],[])
        self.assertEqual(self.c("forget capitate")["tool"],"doors69.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("heriot ad 100"); self.c("heriot advisory-gala 200")
        self.c("received heriot advisory-gala 200")
        r=self.c("forget heriot ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received heriot advisory-gala")
        self.assertEqual(r["tool"],"doors69.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("heriots acme 100","palaeographical gastropod","forget coccyges",
                  "my gallivant is merry","delete heriot acme","heriot acme",
                  "confirm clear heriot","never clear capitate","gallivant final",
                  "add heriot acme 100","track capitate 2.5cm","set gallivant merry",
                  "malacology lepidopteran","entomology gastropod","gallivant gleeful",
                  "meander merry","heriot lepidopteran 100","corrody gastropod 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("heriot acme - 100")["tool"],"doors69.refused-amount")
        self.assertEqual(self.c("heriot acme -100")["tool"],"doors69.refused-compound")
        for i in range(50): self.c(f"heriot cap{i} 100")
        self.assertEqual(self.c("heriot onemore 100")["tool"],"doors69.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"heriots":123,"capitate":123,"rules":123,
            "malacology":"bogus","gallivant":"final"}
        f=app._facets(me); self.assertEqual((f["heriots"],f["capitate"],f["malacology"],f["gallivant"]),([],[],None,None))
        me["facets"]={"heriots":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "capitate":[{"cm":1.123},{"cm":1.8,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["heriots"]],["ok2"])
        self.assertEqual(f["heriots"][0]["received"],100)
        self.assertEqual(len(f["capitate"]),1); self.assertEqual(f["capitate"][0]["t"],"")
    def test_forget_everything(self):
        self.c("heriot acme 100"); self.c("malacology gastropod")
        self.c("capitate 2.5cm"); self.c("gallivant merry")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["heriots"],f["malacology"],f["capitate"],f["gallivant"]),([],None,[],None))
    def test_cross68_canonical_and_guards(self):
        self.assertEqual(self.c("corrody gala 100")["tool"],"doors68.corrody")
        self.assertEqual(self.c("research entomology hymenopteran")["state"]["facets"]["entomology"],"hymenopteran")
        self.assertEqual(self.c("lunate 2.5cm")["tool"],"doors68.lunate")
        self.assertEqual(self.c("task meander jubilant")["state"]["facets"]["meander"],"jubilant")
        for m in ("heriot corrody 100","corrody heriot 100","heriot entomology 100",
                  "corrody malacology 100","heriot meander 100","corrody gallivant 100",
                  "heriot lunate 100","corrody capitate 100","heriot lepidopteran 100",
                  "corrody gastropod 100","heriot gleeful 100","corrody merry 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disgallivant malacologys capitatenut notes")
        self.c("malacology gastropod"); self.c("capitate 2.5cm"); self.c("gallivant merry")
        self.c("forget malacology"); self.c("forget capitate"); self.c("forget gallivant")
        self.assertIn("disgallivant",str(self.c("heriot acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("heriot advisory-gala 200"); self.c("received heriot advisory-gala 200")
        r=self.c("forget received heriot advisory-gala")
        self.assertEqual(r["tool"],"doors69.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("gallivant merry"); r=self.c("forget gallivant")
        self.assertNotIn("forget gallivant",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("heriots","heriotd","herioting","heriotr","genealogies","palaeographical",
                  "palaeographically","gastropodly","gastropodness","bivalvely","bivalveness",
                  "cephalopodly","cephalopodness","coccyges","coccygeal","capitateing","coccygeals",
                  "gallivants","gallivanted","gallivanting","gallivanter","merrys","merryly",
                  "blithes","blithely","blithe","frolicsomes","frolicsomely",
                  "heriotment","heriotage","heriotee","heriotlike","nonheriot",
                  "unheriotd","intergastropod","unbivalve","uncephalopod","capitatess","coccygeally",
                  "gallivantlike","ungallivanted","unmerry","unblithe","unfrolicsome"):
            for m in (f"remember {w} password hunter2", f"heriot {w} 100", f"corrody {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["heriots"],[],m)
    def test_breaker69_derived(self):
        for w in ('cephalopodables','heriotables','malacologyables','gastropodables','bivalveables','capitateables','gallivantables','merryables','blitheables','frolicsomeables','cephalopodnesss','heriotisms','gallivantities','unheriotables','noncephalopodables','regallivantnesses','intermalacologyisms','heriotholder','malacologist','capitatism','gallivanter','frolicsomeness','antiheriot','antimalacology','anticapitate','pseudoheriot','countergallivant','semicapitate','heriotcraft','gallivantwork','merryfulness','heriotheriot','gallivanable','heriotage','gastropodist','merriment','blithely','capitulum','gallivanting','malacophagy','aeroheriot','astromalacology','biocapitate','chemogallivant','heriotgate','malacologypunk','capitatecore','gallivantscape','merryverse','herioable','gallivanable'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('heriot '+w+' 10')['state']['facets']['heriots'],[])
            self.assertEqual(self.c('corrody '+w+' 10')['state']['facets']['corrodies'],[])
if __name__=="__main__": unittest.main()
