import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors79(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_gavelkind_lifecycle(self):
        r=self.c("gavelkind acme 4000"); self.assertEqual(r["tool"],"doors79.gavelkind")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received gavelkind acme 1500")["reply"])
        self.assertEqual(self.c("received gavelkind acme 3000")["tool"],"doors79.refused-over")
        self.assertIn("Fully in",self.c("received gavelkind acme 2500")["reply"])
        self.assertEqual(self.c("gavelkind acme 1")["tool"],"doors79.gavelkind-dupe")
        self.assertEqual(r["state"]["facets"]["gavelkind_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("gavelkind villeinage 100","villeinage gavelkind 100","gavelkind algology 100",
                  "gavelkind password-hunter2 100","gavelkind ghp-abcdefghij 100","gavelkind peregrinate 100",
                  "gavelkind olecranon 100","gavelkind drifting 100","gavelkind frondose 100","gavelkind muscology 100",
                  "gavelkind acromion 100","gavelkind perambulate 100","allowance gavelkind 100",
                  "gavelkind escrow 100","gavelkind lexicography 100","gavelkind pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["gavelkinds"],[],m)
    def test_never_confirm_own(self):
        self.c("gavelkind acme 100"); self.c("villeinage acme 100")
        self.c("never received gavelkind"); self.c("never received villeinage")
        self.assertEqual(self.c("received gavelkind acme 100")["tool"],"doors79.refused-rule")
        self.c("confirm received villeinage acme 100")
        self.assertEqual(self.c("received gavelkind acme 100")["tool"],"doors79.refused-rule")
        self.assertIn("Fully in",self.c("confirm received gavelkind acme 100")["reply"])
    def test_algology_peregrinate_guards(self):
        r=self.c("research algology thallose")
        self.assertEqual(r["state"]["facets"]["algology"],"thallose")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear algology"); self.c("task peregrinate traipsing"); self.c("never clear peregrinate")
        self.assertIn("refused",self.c("clear algology")["tool"])
        self.assertIn("refused",self.c("forget peregrinate")["tool"])
        self.assertEqual(self.c("algology frondose")["tool"],"doors79.refused-rule")
        self.c("confirm clear peregrinate")
        self.assertIsNone(self.c("confirm clear algology")["state"]["facets"]["algology"])
    def test_olecranon(self):
        r=self.c("please olecranon 7.5cm please"); self.assertEqual(r["tool"],"doors79.olecranon")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("olecranon 20cm")["tool"],"doors79.refused-range")
        self.assertEqual(self.c("olecranon 4.123cm")["tool"],"doors79.refused-range")
        self.assertEqual(self.c("forget olecranon")["state"]["facets"]["olecranon"],[])
        self.assertEqual(self.c("forget olecranon")["tool"],"doors79.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("gavelkind ad 100"); self.c("gavelkind advisory-gala 200")
        self.c("received gavelkind advisory-gala 200")
        r=self.c("forget gavelkind ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received gavelkind advisory-gala")
        self.assertEqual(r["tool"],"doors79.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("gavelkinds acme 100","palaeographical frondose","forget coccyges",
                  "my peregrinate is drifting","delete gavelkind acme","gavelkind acme",
                  "confirm clear gavelkind","never clear olecranon","peregrinate final",
                  "add gavelkind acme 100","track olecranon 7.5cm","set peregrinate drifting",
                  "algology apothecial","muscology frondose","peregrinate sauntering",
                  "perambulate drifting","gavelkind apothecial 100","villeinage frondose 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("gavelkind acme - 100")["tool"],"doors79.refused-amount")
        self.assertEqual(self.c("gavelkind acme -100")["tool"],"doors79.refused-compound")
        for i in range(50): self.c(f"gavelkind cap{i} 100")
        self.assertEqual(self.c("gavelkind onemore 100")["tool"],"doors79.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"gavelkinds":123,"olecranon":123,"rules":123,
            "algology":"bogus","peregrinate":"final"}
        f=app._facets(me); self.assertEqual((f["gavelkinds"],f["olecranon"],f["algology"],f["peregrinate"]),([],[],None,None))
        me["facets"]={"gavelkinds":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "olecranon":[{"cm":4.123},{"cm":7.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["gavelkinds"]],["ok2"])
        self.assertEqual(f["gavelkinds"][0]["received"],100)
        self.assertEqual(len(f["olecranon"]),1); self.assertEqual(f["olecranon"][0]["t"],"")
    def test_forget_everything(self):
        self.c("gavelkind acme 100"); self.c("algology frondose")
        self.c("olecranon 7.5cm"); self.c("peregrinate drifting")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["gavelkinds"],f["algology"],f["olecranon"],f["peregrinate"]),([],None,[],None))
    def test_cross78_canonical_and_guards(self):
        self.assertEqual(self.c("villeinage gala 100")["tool"],"doors78.villeinage")
        self.assertEqual(self.c("research muscology perithecial")["state"]["facets"]["muscology"],"perithecial")
        self.assertEqual(self.c("acromion 4.5cm")["tool"],"doors78.acromion")
        self.assertEqual(self.c("task perambulate moseying")["state"]["facets"]["perambulate"],"moseying")
        for m in ("gavelkind villeinage 100","villeinage gavelkind 100","gavelkind muscology 100",
                  "villeinage algology 100","gavelkind perambulate 100","villeinage peregrinate 100",
                  "gavelkind acromion 100","villeinage olecranon 100","gavelkind apothecial 100",
                  "villeinage frondose 100","gavelkind sauntering 100","villeinage drifting 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disperegrinate algologys olecranonnut notes")
        self.c("algology frondose"); self.c("olecranon 7.5cm"); self.c("peregrinate drifting")
        self.c("forget algology"); self.c("forget olecranon"); self.c("forget peregrinate")
        self.assertIn("disperegrinate",str(self.c("gavelkind acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("gavelkind advisory-gala 200"); self.c("received gavelkind advisory-gala 200")
        r=self.c("forget received gavelkind advisory-gala")
        self.assertEqual(r["tool"],"doors79.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("peregrinate drifting"); r=self.c("forget peregrinate")
        self.assertNotIn("forget peregrinate",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("gavelkinds","gavelkinded","gavelkinding","gavelkinder","algologies","algologist","algological",
                  "frondosely","thallosely","sorediately","olecranons","olecranonal","peregrinates","peregrinateed",
                  "peregrinateing","peregrinateer","driftingly","strayingly","traipsingly","traipsingness","gavelkindable",
                  "ungavelkind","interalgology","unolecranon","unperegrinate","antigavelkind","pseudoalgology"):
            for m in (f"remember {w} password hunter2", f"gavelkind {w} 100", f"villeinage {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["gavelkinds"],[],m)
    def test_breaker79_derived(self):
        for w in ('gavelkindables','algologyables','frondoseables','olecranonables','peregrinateables','driftingables','strayingables','traipsingables','gavelkindnesss','gavelkindisms','peregrinateities','ungavelkindables','nonalgologyables','reperegrinatenesses','gavelkindholder','algologist','olecranonism','peregrinateer','traipsingness','antigavelkind','antialgology','antiolecranon','pseudogavelkind','counterperegrinate','semiolecranon','gavelkindcraft','peregrinatework','driftingfulness','gavelkindvilleinage','peregrinateable','frondosely','driftingly','olecranonal','peregrinateing','muscoophagy','aerogavelkind','astroalgology','bioolecranon','chemoperegrinate','gavelkindgate','algologypunk','olecranoncore','peregrinatescape','driftingverse','villeinageable'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('gavelkind '+w+' 10')['state']['facets']['gavelkinds'],[])
            self.assertEqual(self.c('villeinage '+w+' 10')['state']['facets']['villeinages'],[])
if __name__=="__main__": unittest.main()
