import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors80(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_frankalmoign_lifecycle(self):
        r=self.c("frankalmoign acme 4000"); self.assertEqual(r["tool"],"doors80.frankalmoign")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received frankalmoign acme 1500")["reply"])
        self.assertEqual(self.c("received frankalmoign acme 3000")["tool"],"doors80.refused-over")
        self.assertIn("Fully in",self.c("received frankalmoign acme 2500")["reply"])
        self.assertEqual(self.c("frankalmoign acme 1")["tool"],"doors80.frankalmoign-dupe")
        self.assertEqual(r["state"]["facets"]["frankalmoign_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("frankalmoign gavelkind 100","gavelkind frankalmoign 100","frankalmoign conchology 100",
                  "frankalmoign password-hunter2 100","frankalmoign ghp-abcdefghij 100","frankalmoign galavant 100",
                  "frankalmoign xiphoid 100","frankalmoign footloose 100","frankalmoign turbinate 100","frankalmoign algology 100",
                  "frankalmoign olecranon 100","frankalmoign peregrinate 100","allowance frankalmoign 100",
                  "frankalmoign escrow 100","frankalmoign lexicography 100","frankalmoign pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["frankalmoigns"],[],m)
    def test_never_confirm_own(self):
        self.c("frankalmoign acme 100"); self.c("gavelkind acme 100")
        self.c("never received frankalmoign"); self.c("never received gavelkind")
        self.assertEqual(self.c("received frankalmoign acme 100")["tool"],"doors80.refused-rule")
        self.c("confirm received gavelkind acme 100")
        self.assertEqual(self.c("received frankalmoign acme 100")["tool"],"doors80.refused-rule")
        self.assertIn("Fully in",self.c("confirm received frankalmoign acme 100")["reply"])
    def test_conchology_galavant_guards(self):
        r=self.c("research conchology fusiform")
        self.assertEqual(r["state"]["facets"]["conchology"],"fusiform")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear conchology"); self.c("task galavant nomadic"); self.c("never clear galavant")
        self.assertIn("refused",self.c("clear conchology")["tool"])
        self.assertIn("refused",self.c("forget galavant")["tool"])
        self.assertEqual(self.c("conchology turbinate")["tool"],"doors80.refused-rule")
        self.c("confirm clear galavant")
        self.assertIsNone(self.c("confirm clear conchology")["state"]["facets"]["conchology"])
    def test_xiphoid(self):
        r=self.c("please xiphoid 6.5cm please"); self.assertEqual(r["tool"],"doors80.xiphoid")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("xiphoid 20cm")["tool"],"doors80.refused-range")
        self.assertEqual(self.c("xiphoid 3.123cm")["tool"],"doors80.refused-range")
        self.assertEqual(self.c("forget xiphoid")["state"]["facets"]["xiphoid"],[])
        self.assertEqual(self.c("forget xiphoid")["tool"],"doors80.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("frankalmoign ad 100"); self.c("frankalmoign advisory-fete 200")
        self.c("received frankalmoign advisory-fete 200")
        r=self.c("forget frankalmoign ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received frankalmoign advisory-fete")
        self.assertEqual(r["tool"],"doors80.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("frankalmoigns acme 100","palaeographical turbinate","forget coccyges",
                  "my galavant is footloose","delete frankalmoign acme","frankalmoign acme",
                  "confirm clear frankalmoign","never clear xiphoid","galavant final",
                  "add frankalmoign acme 100","track xiphoid 6.5cm","set galavant footloose",
                  "conchology frondose","algology turbinate","galavant drifting",
                  "peregrinate footloose","frankalmoign frondose 100","gavelkind turbinate 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("frankalmoign acme - 100")["tool"],"doors80.refused-amount")
        self.assertEqual(self.c("frankalmoign acme -100")["tool"],"doors80.refused-compound")
        for i in range(50): self.c(f"frankalmoign cap{i} 100")
        self.assertEqual(self.c("frankalmoign onemore 100")["tool"],"doors80.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"frankalmoigns":123,"xiphoid":123,"rules":123,
            "conchology":"bogus","galavant":"final"}
        f=app._facets(me); self.assertEqual((f["frankalmoigns"],f["xiphoid"],f["conchology"],f["galavant"]),([],[],None,None))
        me["facets"]={"frankalmoigns":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "xiphoid":[{"cm":3.123},{"cm":6.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["frankalmoigns"]],["ok2"])
        self.assertEqual(f["frankalmoigns"][0]["received"],100)
        self.assertEqual(len(f["xiphoid"]),1); self.assertEqual(f["xiphoid"][0]["t"],"")
    def test_forget_everything(self):
        self.c("frankalmoign acme 100"); self.c("conchology turbinate")
        self.c("xiphoid 6.5cm"); self.c("galavant footloose")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["frankalmoigns"],f["conchology"],f["xiphoid"],f["galavant"]),([],None,[],None))
    def test_cross79_canonical_and_guards(self):
        self.assertEqual(self.c("gavelkind acme 100")["tool"],"doors79.gavelkind")
        self.assertEqual(self.c("research algology thallose")["state"]["facets"]["algology"],"thallose")
        self.assertEqual(self.c("olecranon 4.5cm")["tool"],"doors79.olecranon")
        self.assertEqual(self.c("task peregrinate traipsing")["state"]["facets"]["peregrinate"],"traipsing")
        for m in ("frankalmoign gavelkind 100","gavelkind frankalmoign 100","frankalmoign algology 100",
                  "gavelkind conchology 100","frankalmoign peregrinate 100","gavelkind galavant 100",
                  "frankalmoign olecranon 100","gavelkind xiphoid 100","frankalmoign frondose 100",
                  "gavelkind turbinate 100","frankalmoign drifting 100","gavelkind footloose 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disgalavant conchologys xiphoidnut notes")
        self.c("conchology turbinate"); self.c("xiphoid 6.5cm"); self.c("galavant footloose")
        self.c("forget conchology"); self.c("forget xiphoid"); self.c("forget galavant")
        self.assertIn("disgalavant",str(self.c("frankalmoign acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("frankalmoign advisory-fete 200"); self.c("received frankalmoign advisory-fete 200")
        r=self.c("forget received frankalmoign advisory-fete")
        self.assertEqual(r["tool"],"doors80.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("galavant footloose"); r=self.c("forget galavant")
        self.assertNotIn("forget galavant",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("frankalmoigns","frankalmoigned","frankalmoigning","frankalmoigner","conchologies","conchologist","conchological",
                  "turbinately","fusiformly","globosely","xiphoids","xiphoidal","galavants","galavanted",
                  "galavanting","galavanter","footloosely","unsettledly","nomadically","nomadicness","frankalmoignable",
                  "unfrankalmoign","interconchology","unxiphoid","ungalavant","antifrankalmoign","pseudoconchology"):
            for m in (f"remember {w} password hunter2", f"frankalmoign {w} 100", f"gavelkind {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["frankalmoigns"],[],m)
    def test_breaker80_derived(self):
        for w in ('frankalmoignables','conchologyables','turbinateables','xiphoidables','galavantables','footlooseables','unsettledables','nomadicables','frankalmoignnesss','frankalmoignisms','galavantities','unfrankalmoignables','nonconchologyables','regalavantnesses','frankalmoignholder','conchologist','xiphoidism','galavanter','nomadicness','antifrankalmoign','anticonchology','antixiphoid','pseudofrankalmoign','countergalavant','semixiphoid','frankalmoigncraft','galavantwork','footloosefulness','frankalmoigngavelkind','galavantable','turbinately','footloosely','xiphoidal','galavanting','algoophagy','aerofrankalmoign','astroconchology','bioxiphoid','chemogalavant','frankalmoigngate','conchologypunk','xiphoidcore','galavantscape','footlooseverse','gavelkindable'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('frankalmoign '+w+' 10')['state']['facets']['frankalmoigns'],[])
            self.assertEqual(self.c('gavelkind '+w+' 10')['state']['facets']['gavelkinds'],[])
if __name__=="__main__": unittest.main()
