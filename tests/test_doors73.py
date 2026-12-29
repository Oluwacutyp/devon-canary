import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors73(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_tallage_lifecycle(self):
        r=self.c("tallage acme 4000"); self.assertEqual(r["tool"],"doors73.tallage")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received tallage acme 1500")["reply"])
        self.assertEqual(self.c("received tallage acme 3000")["tool"],"doors73.refused-over")
        self.assertIn("Fully in",self.c("received tallage acme 2500")["reply"])
        self.assertEqual(self.c("tallage acme 1")["tool"],"doors73.tallage-dupe")
        self.assertEqual(r["state"]["facets"]["tallage_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("tallage quitrent 100","quitrent tallage 100","tallage pteridology 100",
                  "tallage password-hunter2 100","tallage ghp-abcdefghij 100","tallage cavort 100",
                  "tallage trapezium 100","tallage ecstatic 100","tallage leptosporangiate 100","tallage phycology 100",
                  "tallage triquetrum 100","tallage caper 100","allowance tallage 100",
                  "tallage escrow 100","tallage lexicography 100","tallage pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["tallages"],[],m)
    def test_never_confirm_own(self):
        self.c("tallage acme 100"); self.c("quitrent acme 100")
        self.c("never received tallage"); self.c("never received quitrent")
        self.assertEqual(self.c("received tallage acme 100")["tool"],"doors73.refused-rule")
        self.c("confirm received quitrent acme 100")
        self.assertEqual(self.c("received tallage acme 100")["tool"],"doors73.refused-rule")
        self.assertIn("Fully in",self.c("confirm received tallage acme 100")["reply"])
    def test_pteridology_cavort_guards(self):
        r=self.c("research pteridology eusporangiate")
        self.assertEqual(r["state"]["facets"]["pteridology"],"eusporangiate")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear pteridology"); self.c("task cavort triumphant"); self.c("never clear cavort")
        self.assertIn("refused",self.c("clear pteridology")["tool"])
        self.assertIn("refused",self.c("forget cavort")["tool"])
        self.assertEqual(self.c("pteridology leptosporangiate")["tool"],"doors73.refused-rule")
        self.c("confirm clear cavort")
        self.assertIsNone(self.c("confirm clear pteridology")["state"]["facets"]["pteridology"])
    def test_trapezium(self):
        r=self.c("please trapezium 1.7cm please"); self.assertEqual(r["tool"],"doors73.trapezium")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("trapezium 20cm")["tool"],"doors73.refused-range")
        self.assertEqual(self.c("trapezium 1.123cm")["tool"],"doors73.refused-range")
        self.assertEqual(self.c("forget trapezium")["state"]["facets"]["trapezium"],[])
        self.assertEqual(self.c("forget trapezium")["tool"],"doors73.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("tallage ad 100"); self.c("tallage advisory-gala 200")
        self.c("received tallage advisory-gala 200")
        r=self.c("forget tallage ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received tallage advisory-gala")
        self.assertEqual(r["tool"],"doors73.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("tallages acme 100","palaeographical leptosporangiate","forget coccyges",
                  "my cavort is ecstatic","delete tallage acme","tallage acme",
                  "confirm clear tallage","never clear trapezium","cavort final",
                  "add tallage acme 100","track trapezium 2.2cm","set cavort ecstatic",
                  "pteridology rhodophyte","phycology leptosporangiate","cavort euphoric",
                  "caper ecstatic","tallage rhodophyte 100","quitrent leptosporangiate 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("tallage acme - 100")["tool"],"doors73.refused-amount")
        self.assertEqual(self.c("tallage acme -100")["tool"],"doors73.refused-compound")
        for i in range(50): self.c(f"tallage cap{i} 100")
        self.assertEqual(self.c("tallage onemore 100")["tool"],"doors73.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"tallages":123,"trapezium":123,"rules":123,
            "pteridology":"bogus","cavort":"final"}
        f=app._facets(me); self.assertEqual((f["tallages"],f["trapezium"],f["pteridology"],f["cavort"]),([],[],None,None))
        me["facets"]={"tallages":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "trapezium":[{"cm":1.123},{"cm":1.7,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["tallages"]],["ok2"])
        self.assertEqual(f["tallages"][0]["received"],100)
        self.assertEqual(len(f["trapezium"]),1); self.assertEqual(f["trapezium"][0]["t"],"")
    def test_forget_everything(self):
        self.c("tallage acme 100"); self.c("pteridology leptosporangiate")
        self.c("trapezium 2.2cm"); self.c("cavort ecstatic")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["tallages"],f["pteridology"],f["trapezium"],f["cavort"]),([],None,[],None))
    def test_cross72_canonical_and_guards(self):
        self.assertEqual(self.c("quitrent gala 100")["tool"],"doors72.quitrent")
        self.assertEqual(self.c("research phycology chlorophyte")["state"]["facets"]["phycology"],"chlorophyte")
        self.assertEqual(self.c("triquetrum 1.5cm")["tool"],"doors72.triquetrum")
        self.assertEqual(self.c("task caper overjoyed")["state"]["facets"]["caper"],"overjoyed")
        for m in ("tallage quitrent 100","quitrent tallage 100","tallage phycology 100",
                  "quitrent pteridology 100","tallage caper 100","quitrent cavort 100",
                  "tallage triquetrum 100","quitrent trapezium 100","tallage rhodophyte 100",
                  "quitrent leptosporangiate 100","tallage euphoric 100","quitrent ecstatic 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: discavort pteridologys trapeziumnut notes")
        self.c("pteridology leptosporangiate"); self.c("trapezium 2.2cm"); self.c("cavort ecstatic")
        self.c("forget pteridology"); self.c("forget trapezium"); self.c("forget cavort")
        self.assertIn("discavort",str(self.c("tallage acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("tallage advisory-gala 200"); self.c("received tallage advisory-gala 200")
        r=self.c("forget received tallage advisory-gala")
        self.assertEqual(r["tool"],"doors73.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("cavort ecstatic"); r=self.c("forget cavort")
        self.assertNotIn("forget cavort",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("tallages","tallaged","tallageing","tallager","genealogies","palaeographical",
                  "palaeographically","leptosporangiately","leptosporangiateness","eusporangiately","eusporangiateness",
                  "heterosporously","heterosporousness","coccyges","coccygeal","trapeziuming","coccygeals",
                  "cavorts","cavorted","cavorting","cavorter","ecstatics","ecstaticly",
                  "exultants","exultantly","exultant","triumphants","triumphantly",
                  "tallagement","tallageage","tallageee","tallagelike","nontallage",
                  "untallaged","interleptosporangiate","uneusporangiate","unheterosporous","trapeziumss","coccygeally",
                  "cavortlike","uncavorted","unecstatic","unexultant","untriumphant"):
            for m in (f"remember {w} password hunter2", f"tallage {w} 100", f"quitrent {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["tallages"],[],m)
    def test_breaker73_derived(self):
        for w in ('heterosporousables','tallageables','pteridologyables','leptosporangiateables','eusporangiateables','trapeziumables','cavortables','ecstaticables','exultantables','triumphantables','heterosporousnesss','tallageisms','cavortities','untallageables','nonheterosporousables','recavortnesses','interpteridologyisms','tallageholder','pteridologist','trapeziumism','cavorter','triumphantness','antitallage','antipteridology','antitrapezium','pseudotallage','countercavort','semitrapezium','tallagecraft','cavortwork','ecstaticfulness','tallagetallage','cavortable','tallager','leptosporangiately','ecstatically','exultantly','trapezial','cavorting','pteridophagy','aerotallage','astropteridology','biotrapezium','chemocavort','tallagegate','pteridologypunk','trapeziumcore','cavortscape','ecstaticverse','tallagable'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('tallage '+w+' 10')['state']['facets']['tallages'],[])
            self.assertEqual(self.c('quitrent '+w+' 10')['state']['facets']['quitrents'],[])
if __name__=="__main__": unittest.main()
