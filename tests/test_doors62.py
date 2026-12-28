import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors62(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_disbursement_lifecycle(self):
        r=self.c("disbursement acme 4000"); self.assertEqual(r["tool"],"doors62.disbursement")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received disbursement acme 1500")["reply"])
        self.assertEqual(self.c("received disbursement acme 3000")["tool"],"doors62.refused-over")
        self.assertIn("Fully in",self.c("received disbursement acme 2500")["reply"])
        self.assertEqual(self.c("disbursement acme 1")["tool"],"doors62.disbursement-dupe")
        self.assertEqual(r["state"]["facets"]["disbursement_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("disbursement payout 100","payout disbursement 100","disbursement codicology 100",
                  "disbursement password-hunter2 100","disbursement ghp-abcdefghij 100","disbursement excursion 100",
                  "disbursement metatarsal 100","disbursement scenic 100","disbursement parchment 100","disbursement epigraphy 100",
                  "disbursement metacarpal 100","disbursement hiatus 100","allowance disbursement 100",
                  "disbursement escrow 100","disbursement lexicography 100","disbursement pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["disbursements"],[],m)
    def test_never_confirm_own(self):
        self.c("disbursement acme 100"); self.c("payout acme 100")
        self.c("never received disbursement"); self.c("never received payout")
        self.assertEqual(self.c("received disbursement acme 100")["tool"],"doors62.refused-rule")
        self.c("confirm received payout acme 100")
        self.assertEqual(self.c("received disbursement acme 100")["tool"],"doors62.refused-rule")
        self.assertIn("Fully in",self.c("confirm received disbursement acme 100")["reply"])
    def test_codicology_excursion_guards(self):
        r=self.c("research codicology vellum")
        self.assertEqual(r["state"]["facets"]["codicology"],"vellum")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear codicology"); self.c("task excursion coastal"); self.c("never clear excursion")
        self.assertIn("refused",self.c("clear codicology")["tool"])
        self.assertIn("refused",self.c("forget excursion")["tool"])
        self.assertEqual(self.c("codicology parchment")["tool"],"doors62.refused-rule")
        self.c("confirm clear excursion")
        self.assertIsNone(self.c("confirm clear codicology")["state"]["facets"]["codicology"])
    def test_metatarsal(self):
        r=self.c("please metatarsal 7.5cm please"); self.assertEqual(r["tool"],"doors62.metatarsal")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("metatarsal 20cm")["tool"],"doors62.refused-range")
        self.assertEqual(self.c("metatarsal 7.123cm")["tool"],"doors62.refused-range")
        self.assertEqual(self.c("forget metatarsal")["state"]["facets"]["metatarsal"],[])
        self.assertEqual(self.c("forget metatarsal")["tool"],"doors62.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("disbursement ad 100"); self.c("disbursement advisory-gala 200")
        self.c("received disbursement advisory-gala 200")
        r=self.c("forget disbursement ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received disbursement advisory-gala")
        self.assertEqual(r["tool"],"doors62.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("disbursements acme 100","palaeographical parchment","forget coccyges",
                  "my excursion is scenic","delete disbursement acme","disbursement acme",
                  "confirm clear disbursement","never clear metatarsal","excursion final",
                  "add disbursement acme 100","track metatarsal 5cm","set excursion scenic",
                  "codicology hieratic","epigraphy parchment","excursion dreamy",
                  "hiatus scenic","disbursement hieratic 100","payout parchment 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("disbursement acme - 100")["tool"],"doors62.refused-amount")
        self.assertEqual(self.c("disbursement acme -100")["tool"],"doors62.refused-compound")
        for i in range(50): self.c(f"disbursement cap{i} 100")
        self.assertEqual(self.c("disbursement onemore 100")["tool"],"doors62.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"disbursements":123,"metatarsal":123,"rules":123,
            "codicology":"bogus","excursion":"final"}
        f=app._facets(me); self.assertEqual((f["disbursements"],f["metatarsal"],f["codicology"],f["excursion"]),([],[],None,None))
        me["facets"]={"disbursements":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "metatarsal":[{"cm":7.123},{"cm":7.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["disbursements"]],["ok2"])
        self.assertEqual(f["disbursements"][0]["received"],100)
        self.assertEqual(len(f["metatarsal"]),1); self.assertEqual(f["metatarsal"][0]["t"],"")
    def test_forget_everything(self):
        self.c("disbursement acme 100"); self.c("codicology parchment")
        self.c("metatarsal 5cm"); self.c("excursion scenic")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["disbursements"],f["codicology"],f["metatarsal"],f["excursion"]),([],None,[],None))
    def test_cross61_canonical_and_guards(self):
        self.assertEqual(self.c("payout gala 100")["tool"],"doors61.payout")
        self.assertEqual(self.c("research epigraphy demotic")["state"]["facets"]["epigraphy"],"demotic")
        self.assertEqual(self.c("metacarpal 7cm")["tool"],"doors61.metacarpal")
        self.assertEqual(self.c("task hiatus bucolic")["state"]["facets"]["hiatus"],"bucolic")
        for m in ("disbursement payout 100","payout disbursement 100","disbursement epigraphy 100",
                  "payout codicology 100","disbursement hiatus 100","payout excursion 100",
                  "disbursement metacarpal 100","payout metatarsal 100","disbursement hieratic 100",
                  "payout parchment 100","disbursement dreamy 100","payout scenic 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disexcursion codicologys metatarsalnut notes")
        self.c("codicology parchment"); self.c("metatarsal 5cm"); self.c("excursion scenic")
        self.c("forget codicology"); self.c("forget metatarsal"); self.c("forget excursion")
        self.assertIn("disexcursion",str(self.c("disbursement acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("disbursement advisory-gala 200"); self.c("received disbursement advisory-gala 200")
        r=self.c("forget received disbursement advisory-gala")
        self.assertEqual(r["tool"],"doors62.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("excursion scenic"); r=self.c("forget excursion")
        self.assertNotIn("forget excursion",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("disbursements","disbursementd","disbursementing","disbursementr","genealogies","palaeographical",
                  "palaeographically","parchmently","parchmentness","vellumly","vellumness",
                  "papyrusly","papyrusness","coccyges","coccygeal","metatarsaling","coccygeals",
                  "excursions","excursioned","excursioning","excursioner","scenics","scenicly",
                  "rustics","rusticly","rustic","coastals","coastally",
                  "disbursementment","disbursementage","disbursementee","disbursementlike","nondisbursement",
                  "undisbursementd","interparchment","unvellum","unpapyrus","metatarsalss","coccygeally",
                  "excursionlike","unexcursioned","unscenic","unrustic","uncoastal"):
            for m in (f"remember {w} password hunter2", f"disbursement {w} 100", f"payout {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["disbursements"],[],m)
    def test_breaker62_derived(self):
        for w in ('codicologer', 'codicologers', 'codicologic', 'codicologicalal', 'codicologicalally', 'codicologs', 'interpapyru', 'nonpapyru', 'papyru', 'papyrud', 'papyrue', 'papyrueed', 'papyrueing', 'papyruical', 'papyruically', 'papyruies', 'papyruologies', 'papyruologist', 'papyruology', 'postpapyru', 'prepapyru', 'repapyru', 'repapyrueing', 'repapyruing', 'unpapyru', 'unpapyrud', 'unpapyrued', 'unpapyrueed', 'unpapyrueing', 'unpapyruing'):
            for m in (f"remember {w} password hunter2", f"disbursement {w} 100", f"payout {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["disbursements"],[],m)
if __name__=="__main__": unittest.main()
