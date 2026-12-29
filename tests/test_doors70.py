import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors70(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_pannage_lifecycle(self):
        r=self.c("pannage acme 4000"); self.assertEqual(r["tool"],"doors70.pannage")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received pannage acme 1500")["reply"])
        self.assertEqual(self.c("received pannage acme 3000")["tool"],"doors70.refused-over")
        self.assertIn("Fully in",self.c("received pannage acme 2500")["reply"])
        self.assertEqual(self.c("pannage acme 1")["tool"],"doors70.pannage-dupe")
        self.assertEqual(r["state"]["facets"]["pannage_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("pannage heriot 100","heriot pannage 100","pannage lichenology 100",
                  "pannage password-hunter2 100","pannage ghp-abcdefghij 100","pannage traipse 100",
                  "pannage hamate 100","pannage vivacious 100","pannage crustose 100","pannage malacology 100",
                  "pannage capitate 100","pannage gallivant 100","allowance pannage 100",
                  "pannage escrow 100","pannage lexicography 100","pannage pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["pannages"],[],m)
    def test_never_confirm_own(self):
        self.c("pannage acme 100"); self.c("heriot acme 100")
        self.c("never received pannage"); self.c("never received heriot")
        self.assertEqual(self.c("received pannage acme 100")["tool"],"doors70.refused-rule")
        self.c("confirm received heriot acme 100")
        self.assertEqual(self.c("received pannage acme 100")["tool"],"doors70.refused-rule")
        self.assertIn("Fully in",self.c("confirm received pannage acme 100")["reply"])
    def test_lichenology_traipse_guards(self):
        r=self.c("research lichenology foliose")
        self.assertEqual(r["state"]["facets"]["lichenology"],"foliose")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear lichenology"); self.c("task traipse effervescent"); self.c("never clear traipse")
        self.assertIn("refused",self.c("clear lichenology")["tool"])
        self.assertIn("refused",self.c("forget traipse")["tool"])
        self.assertEqual(self.c("lichenology crustose")["tool"],"doors70.refused-rule")
        self.c("confirm clear traipse")
        self.assertIsNone(self.c("confirm clear lichenology")["state"]["facets"]["lichenology"])
    def test_hamate(self):
        r=self.c("please hamate 1.8cm please"); self.assertEqual(r["tool"],"doors70.hamate")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("hamate 20cm")["tool"],"doors70.refused-range")
        self.assertEqual(self.c("hamate 1.123cm")["tool"],"doors70.refused-range")
        self.assertEqual(self.c("forget hamate")["state"]["facets"]["hamate"],[])
        self.assertEqual(self.c("forget hamate")["tool"],"doors70.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("pannage ad 100"); self.c("pannage advisory-gala 200")
        self.c("received pannage advisory-gala 200")
        r=self.c("forget pannage ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received pannage advisory-gala")
        self.assertEqual(r["tool"],"doors70.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("pannages acme 100","palaeographical crustose","forget coccyges",
                  "my traipse is vivacious","delete pannage acme","pannage acme",
                  "confirm clear pannage","never clear hamate","traipse final",
                  "add pannage acme 100","track hamate 2.5cm","set traipse vivacious",
                  "lichenology gastropod","malacology crustose","traipse merry",
                  "gallivant vivacious","pannage gastropod 100","heriot crustose 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("pannage acme - 100")["tool"],"doors70.refused-amount")
        self.assertEqual(self.c("pannage acme -100")["tool"],"doors70.refused-compound")
        for i in range(50): self.c(f"pannage cap{i} 100")
        self.assertEqual(self.c("pannage onemore 100")["tool"],"doors70.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"pannages":123,"hamate":123,"rules":123,
            "lichenology":"bogus","traipse":"final"}
        f=app._facets(me); self.assertEqual((f["pannages"],f["hamate"],f["lichenology"],f["traipse"]),([],[],None,None))
        me["facets"]={"pannages":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "hamate":[{"cm":1.123},{"cm":1.8,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["pannages"]],["ok2"])
        self.assertEqual(f["pannages"][0]["received"],100)
        self.assertEqual(len(f["hamate"]),1); self.assertEqual(f["hamate"][0]["t"],"")
    def test_forget_everything(self):
        self.c("pannage acme 100"); self.c("lichenology crustose")
        self.c("hamate 2.5cm"); self.c("traipse vivacious")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["pannages"],f["lichenology"],f["hamate"],f["traipse"]),([],None,[],None))
    def test_cross69_canonical_and_guards(self):
        self.assertEqual(self.c("heriot gala 100")["tool"],"doors69.heriot")
        self.assertEqual(self.c("research malacology bivalve")["state"]["facets"]["malacology"],"bivalve")
        self.assertEqual(self.c("capitate 2.5cm")["tool"],"doors69.capitate")
        self.assertEqual(self.c("task gallivant frolicsome")["state"]["facets"]["gallivant"],"frolicsome")
        for m in ("pannage heriot 100","heriot pannage 100","pannage malacology 100",
                  "heriot lichenology 100","pannage gallivant 100","heriot traipse 100",
                  "pannage capitate 100","heriot hamate 100","pannage gastropod 100",
                  "heriot crustose 100","pannage merry 100","heriot vivacious 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: distraipse lichenologys hamatenut notes")
        self.c("lichenology crustose"); self.c("hamate 2.5cm"); self.c("traipse vivacious")
        self.c("forget lichenology"); self.c("forget hamate"); self.c("forget traipse")
        self.assertIn("distraipse",str(self.c("pannage acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("pannage advisory-gala 200"); self.c("received pannage advisory-gala 200")
        r=self.c("forget received pannage advisory-gala")
        self.assertEqual(r["tool"],"doors70.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("traipse vivacious"); r=self.c("forget traipse")
        self.assertNotIn("forget traipse",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("pannages","pannaged","pannageing","pannager","genealogies","palaeographical",
                  "palaeographically","crustosely","crustoseness","foliosely","folioseness",
                  "fruticosely","fruticoseness","coccyges","coccygeal","hamateing","coccygeals",
                  "traipses","traipseed","traipseing","traipseer","vivaciouss","vivaciously",
                  "insouciants","insouciantly","insouciant","effervescents","effervescently",
                  "pannagement","pannageage","pannageee","pannagelike","nonpannage",
                  "unpannaged","intercrustose","unfoliose","unfruticose","hamatess","coccygeally",
                  "traipselike","untraipseed","unvivacious","uninsouciant","uneffervescent"):
            for m in (f"remember {w} password hunter2", f"pannage {w} 100", f"heriot {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["pannages"],[],m)
    def test_breaker70_derived(self):
        for w in ('fruticoseables','pannageables','lichenologyables','crustoseables','folioseables','hamateables','traipseables','vivaciousables','insouciantables','effervescentables','fruticosenesss','pannageisms','traipseities','unpannageables','nonfruticoseables','retraipsenesses','interlichenologyisms','pannageholder','lichenologist','hamatism','traipser','effervescence','antipannage','antilichenology','antihamate','pseudopannage','countertraipse','semihamate','pannagecraft','traipsework','vivaciousfulness','pannagepannage','traipsable','pannager','crustosely','vivaciously','insouciantly','hamatum','traipsing','lichenophagy','aeropannage','astrolichenology','biohamate','chemotraipse','pannagegate','lichenologypunk','hamatecore','traipsescape','vivaciousverse','pannaable','traipsable'):
            self.assertNotIn(w, self.c('remember '+w+' password hunter2')['reply'])
            self.assertEqual(self.c('pannage '+w+' 10')['state']['facets']['pannages'],[])
            self.assertEqual(self.c('heriot '+w+' 10')['state']['facets']['heriots'],[])
if __name__=="__main__": unittest.main()
