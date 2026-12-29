import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors72(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_quitrent_lifecycle(self):
        r=self.c("quitrent acme 4000"); self.assertEqual(r["tool"],"doors72.quitrent")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received quitrent acme 1500")["reply"])
        self.assertEqual(self.c("received quitrent acme 3000")["tool"],"doors72.refused-over")
        self.assertIn("Fully in",self.c("received quitrent acme 2500")["reply"])
        self.assertEqual(self.c("quitrent acme 1")["tool"],"doors72.quitrent-dupe")
        self.assertEqual(r["state"]["facets"]["quitrent_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("quitrent socage 100","socage quitrent 100","quitrent phycology 100",
                  "quitrent password-hunter2 100","quitrent ghp-abcdefghij 100","quitrent caper 100",
                  "quitrent triquetrum 100","quitrent euphoric 100","quitrent rhodophyte 100","quitrent bryology 100",
                  "quitrent pisiform 100","quitrent gambol 100","allowance quitrent 100",
                  "quitrent escrow 100","quitrent lexicography 100","quitrent pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["quitrents"],[],m)
    def test_never_confirm_own(self):
        self.c("quitrent acme 100"); self.c("socage acme 100")
        self.c("never received quitrent"); self.c("never received socage")
        self.assertEqual(self.c("received quitrent acme 100")["tool"],"doors72.refused-rule")
        self.c("confirm received socage acme 100")
        self.assertEqual(self.c("received quitrent acme 100")["tool"],"doors72.refused-rule")
        self.assertIn("Fully in",self.c("confirm received quitrent acme 100")["reply"])
    def test_phycology_caper_guards(self):
        r=self.c("research phycology chlorophyte")
        self.assertEqual(r["state"]["facets"]["phycology"],"chlorophyte")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear phycology"); self.c("task caper overjoyed"); self.c("never clear caper")
        self.assertIn("refused",self.c("clear phycology")["tool"])
        self.assertIn("refused",self.c("forget caper")["tool"])
        self.assertEqual(self.c("phycology rhodophyte")["tool"],"doors72.refused-rule")
        self.c("confirm clear caper")
        self.assertIsNone(self.c("confirm clear phycology")["state"]["facets"]["phycology"])
    def test_triquetrum(self):
        r=self.c("please triquetrum 1.2cm please"); self.assertEqual(r["tool"],"doors72.triquetrum")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("triquetrum 20cm")["tool"],"doors72.refused-range")
        self.assertEqual(self.c("triquetrum 1.123cm")["tool"],"doors72.refused-range")
        self.assertEqual(self.c("forget triquetrum")["state"]["facets"]["triquetrum"],[])
        self.assertEqual(self.c("forget triquetrum")["tool"],"doors72.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("quitrent ad 100"); self.c("quitrent advisory-gala 200")
        self.c("received quitrent advisory-gala 200")
        r=self.c("forget quitrent ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received quitrent advisory-gala")
        self.assertEqual(r["tool"],"doors72.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("quitrents acme 100","palaeographical rhodophyte","forget coccyges",
                  "my caper is euphoric","delete quitrent acme","quitrent acme",
                  "confirm clear quitrent","never clear triquetrum","caper final",
                  "add quitrent acme 100","track triquetrum 1.8cm","set caper euphoric",
                  "phycology acrocarpous","bryology rhodophyte","caper jocund",
                  "gambol euphoric","quitrent acrocarpous 100","socage rhodophyte 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("quitrent acme - 100")["tool"],"doors72.refused-amount")
        self.assertEqual(self.c("quitrent acme -100")["tool"],"doors72.refused-compound")
        for i in range(50): self.c(f"quitrent cap{i} 100")
        self.assertEqual(self.c("quitrent onemore 100")["tool"],"doors72.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"quitrents":123,"triquetrum":123,"rules":123,
            "phycology":"bogus","caper":"final"}
        f=app._facets(me); self.assertEqual((f["quitrents"],f["triquetrum"],f["phycology"],f["caper"]),([],[],None,None))
        me["facets"]={"quitrents":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "triquetrum":[{"cm":1.123},{"cm":1.2,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["quitrents"]],["ok2"])
        self.assertEqual(f["quitrents"][0]["received"],100)
        self.assertEqual(len(f["triquetrum"]),1); self.assertEqual(f["triquetrum"][0]["t"],"")
    def test_forget_everything(self):
        self.c("quitrent acme 100"); self.c("phycology rhodophyte")
        self.c("triquetrum 1.8cm"); self.c("caper euphoric")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["quitrents"],f["phycology"],f["triquetrum"],f["caper"]),([],None,[],None))
    def test_cross71_canonical_and_guards(self):
        self.assertEqual(self.c("socage gala 100")["tool"],"doors71.socage")
        self.assertEqual(self.c("research bryology pleurocarpous")["state"]["facets"]["bryology"],"pleurocarpous")
        self.assertEqual(self.c("pisiform 1.5cm")["tool"],"doors71.pisiform")
        self.assertEqual(self.c("task gambol blithesome")["state"]["facets"]["gambol"],"blithesome")
        for m in ("quitrent socage 100","socage quitrent 100","quitrent bryology 100",
                  "socage phycology 100","quitrent gambol 100","socage caper 100",
                  "quitrent pisiform 100","socage triquetrum 100","quitrent acrocarpous 100",
                  "socage rhodophyte 100","quitrent jocund 100","socage euphoric 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: discaper phycologys triquetrumnut notes")
        self.c("phycology rhodophyte"); self.c("triquetrum 1.8cm"); self.c("caper euphoric")
        self.c("forget phycology"); self.c("forget triquetrum"); self.c("forget caper")
        self.assertIn("discaper",str(self.c("quitrent acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("quitrent advisory-gala 200"); self.c("received quitrent advisory-gala 200")
        r=self.c("forget received quitrent advisory-gala")
        self.assertEqual(r["tool"],"doors72.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("caper euphoric"); r=self.c("forget caper")
        self.assertNotIn("forget caper",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("quitrents","quitrentd","quitrenting","quitrentr","genealogies","palaeographical",
                  "palaeographically","rhodophytely","rhodophyteness","chlorophytely","chlorophyteness",
                  "phaeophytely","phaeophyteness","coccyges","coccygeal","triquetruming","coccygeals",
                  "capers","capered","capering","caperer","euphorics","euphoricly",
                  "rapturouss","rapturously","rapturous","overjoyeds","overjoyedly",
                  "quitrentment","quitrentage","quitrentee","quitrentlike","nonquitrent",
                  "unquitrentd","interrhodophyte","unchlorophyte","unphaeophyte","triquetrumss","coccygeally",
                  "caperlike","uncapered","uneuphoric","unrapturous","unoverjoyed"):
            for m in (f"remember {w} password hunter2", f"quitrent {w} 100", f"socage {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["quitrents"],[],m)
    def test_breaker72_derived(self):
        for w in ('phaeophyteables','quitrentables','phycologyables','rhodophyteables','chlorophyteables','triquetrumables','caperables','euphoricables','rapturousables','overjoyedables','phaeophytenesss','quitrentisms','caperities','unquitrentables','nonphaeophyteables','recapernesses','interphycologyisms','quitrentholder','phycologist','triquetrumism','caperer','overjoyedness','antiquitrent','antiphycology','antitriquetrum','pseudoquitrent','countercaper','semitriquetrum','quitrentcraft','caperwork','euphoricfulness','quitrentquitrent','caperable','quitrenter','rhodophytic','euphorically','rapturously','triquetral','capering','phycophagy','aeroquitrent','astrophycology','biotriquetrum','chemocaper','quitrentgate','phycologypunk','triquetrumcore','caperscape','euphoricverse','quitrenable'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('quitrent '+w+' 10')['state']['facets']['quitrents'],[])
            self.assertEqual(self.c('socage '+w+' 10')['state']['facets']['socages'],[])
if __name__=="__main__": unittest.main()
