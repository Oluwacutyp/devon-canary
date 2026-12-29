import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors78(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_villeinage_lifecycle(self):
        r=self.c("villeinage acme 4000"); self.assertEqual(r["tool"],"doors78.villeinage")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received villeinage acme 1500")["reply"])
        self.assertEqual(self.c("received villeinage acme 3000")["tool"],"doors78.refused-over")
        self.assertIn("Fully in",self.c("received villeinage acme 2500")["reply"])
        self.assertEqual(self.c("villeinage acme 1")["tool"],"doors78.villeinage-dupe")
        self.assertEqual(r["state"]["facets"]["villeinage_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("villeinage burgage 100","burgage villeinage 100","villeinage muscology 100",
                  "villeinage password-hunter2 100","villeinage ghp-abcdefghij 100","villeinage perambulate 100",
                  "villeinage acromion 100","villeinage sauntering 100","villeinage apothecial 100","villeinage hepaticology 100",
                  "villeinage coracoid 100","villeinage stroll 100","allowance villeinage 100",
                  "villeinage escrow 100","villeinage lexicography 100","villeinage pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["villeinages"],[],m)
    def test_never_confirm_own(self):
        self.c("villeinage acme 100"); self.c("burgage acme 100")
        self.c("never received villeinage"); self.c("never received burgage")
        self.assertEqual(self.c("received villeinage acme 100")["tool"],"doors78.refused-rule")
        self.c("confirm received burgage acme 100")
        self.assertEqual(self.c("received villeinage acme 100")["tool"],"doors78.refused-rule")
        self.assertIn("Fully in",self.c("confirm received villeinage acme 100")["reply"])
    def test_muscology_perambulate_guards(self):
        r=self.c("research muscology perithecial")
        self.assertEqual(r["state"]["facets"]["muscology"],"perithecial")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear muscology"); self.c("task perambulate moseying"); self.c("never clear perambulate")
        self.assertIn("refused",self.c("clear muscology")["tool"])
        self.assertIn("refused",self.c("forget perambulate")["tool"])
        self.assertEqual(self.c("muscology apothecial")["tool"],"doors78.refused-rule")
        self.c("confirm clear perambulate")
        self.assertIsNone(self.c("confirm clear muscology")["state"]["facets"]["muscology"])
    def test_acromion(self):
        r=self.c("please acromion 4.5cm please"); self.assertEqual(r["tool"],"doors78.acromion")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("acromion 20cm")["tool"],"doors78.refused-range")
        self.assertEqual(self.c("acromion 2.123cm")["tool"],"doors78.refused-range")
        self.assertEqual(self.c("forget acromion")["state"]["facets"]["acromion"],[])
        self.assertEqual(self.c("forget acromion")["tool"],"doors78.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("villeinage ad 100"); self.c("villeinage advisory-gala 200")
        self.c("received villeinage advisory-gala 200")
        r=self.c("forget villeinage ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received villeinage advisory-gala")
        self.assertEqual(r["tool"],"doors78.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("villeinages acme 100","palaeographical apothecial","forget coccyges",
                  "my perambulate is sauntering","delete villeinage acme","villeinage acme",
                  "confirm clear villeinage","never clear acromion","perambulate final",
                  "add villeinage acme 100","track acromion 4.5cm","set perambulate sauntering",
                  "muscology thalloid","hepaticology apothecial","perambulate aimless",
                  "stroll sauntering","villeinage thalloid 100","burgage apothecial 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("villeinage acme - 100")["tool"],"doors78.refused-amount")
        self.assertEqual(self.c("villeinage acme -100")["tool"],"doors78.refused-compound")
        for i in range(50): self.c(f"villeinage cap{i} 100")
        self.assertEqual(self.c("villeinage onemore 100")["tool"],"doors78.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"villeinages":123,"acromion":123,"rules":123,
            "muscology":"bogus","perambulate":"final"}
        f=app._facets(me); self.assertEqual((f["villeinages"],f["acromion"],f["muscology"],f["perambulate"]),([],[],None,None))
        me["facets"]={"villeinages":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "acromion":[{"cm":2.123},{"cm":4.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["villeinages"]],["ok2"])
        self.assertEqual(f["villeinages"][0]["received"],100)
        self.assertEqual(len(f["acromion"]),1); self.assertEqual(f["acromion"][0]["t"],"")
    def test_forget_everything(self):
        self.c("villeinage acme 100"); self.c("muscology apothecial")
        self.c("acromion 4.5cm"); self.c("perambulate sauntering")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["villeinages"],f["muscology"],f["acromion"],f["perambulate"]),([],None,[],None))
    def test_cross77_canonical_and_guards(self):
        self.assertEqual(self.c("burgage gala 100")["tool"],"doors77.burgage")
        self.assertEqual(self.c("research hepaticology squamulose")["state"]["facets"]["hepaticology"],"squamulose")
        self.assertEqual(self.c("coracoid 4.5cm")["tool"],"doors77.coracoid")
        self.assertEqual(self.c("task stroll itinerant")["state"]["facets"]["stroll"],"itinerant")
        for m in ("villeinage burgage 100","burgage villeinage 100","villeinage hepaticology 100",
                  "burgage muscology 100","villeinage stroll 100","burgage perambulate 100",
                  "villeinage coracoid 100","burgage acromion 100","villeinage thalloid 100",
                  "burgage apothecial 100","villeinage aimless 100","burgage sauntering 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disperambulate muscologys acromionnut notes")
        self.c("muscology apothecial"); self.c("acromion 4.5cm"); self.c("perambulate sauntering")
        self.c("forget muscology"); self.c("forget acromion"); self.c("forget perambulate")
        self.assertIn("disperambulate",str(self.c("villeinage acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("villeinage advisory-gala 200"); self.c("received villeinage advisory-gala 200")
        r=self.c("forget received villeinage advisory-gala")
        self.assertEqual(r["tool"],"doors78.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("perambulate sauntering"); r=self.c("forget perambulate")
        self.assertNotIn("forget perambulate",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("villeinages","villeinaged","villeinaging","villeinager","muscologies","muscologist","muscological",
                  "apothecially","perithecially","isidiately","acromions","acromional","perambulates","perambulateed",
                  "perambulateing","perambulateer","saunteringly","loiteringly","moseyingly","moseyingness","villeinageable",
                  "unvilleinage","intermuscology","unacromion","unperambulate","antivilleinage","pseudomuscology"):
            for m in (f"remember {w} password hunter2", f"villeinage {w} 100", f"burgage {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["villeinages"],[],m)
    def test_breaker78_derived(self):
        for w in ('villeinageables','muscologyables','apothecialables','acromionables','perambulateables','saunteringables','loiteringables','moseyingables','villeinagenesss','villeinageisms','perambulateities','unvilleinageables','nonmuscologyables','reperambulatenesses','villeinageholder','muscologist','acromionism','perambulateer','moseyingness','antivilleinage','antimuscology','antiacromion','pseudovilleinage','counterperambulate','semiacromion','villeinagecraft','perambulatework','saunteringfulness','villeinageburgage','perambulateable','apothecially','saunteringly','acromional','perambulateing','hepaticophagy','aerovilleinage','astromuscology','bioacromion','chemoperambulate','villeinagegate','muscologypunk','acromioncore','perambulatescape','saunteringverse','burgageable'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('villeinage '+w+' 10')['state']['facets']['villeinages'],[])
            self.assertEqual(self.c('burgage '+w+' 10')['state']['facets']['burgages'],[])
if __name__=="__main__": unittest.main()
