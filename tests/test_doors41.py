import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors41(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_bequest_lifecycle(self):
        r=self.c("bequest acme 4000"); self.assertEqual(r["tool"],"doors41.bequest")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received bequest acme 1500")["reply"])
        self.assertEqual(self.c("received bequest acme 3000")["tool"],"doors41.refused-over")
        self.assertIn("Fully in",self.c("received bequest acme 2500")["reply"])
        self.assertEqual(self.c("bequest acme 1")["tool"],"doors41.bequest-dupe")
        self.assertEqual(r["state"]["facets"]["bequest_expected_total"],4000)
    def test_reserved_secret_cross(self):
        for m in ("bequest annuity 100","annuity bequest 100","bequest teleology 100",
                  "bequest password-hunter2 100","bequest ghp-abcdefghij 100","bequest intervals 100",
                  "bequest bicep 100","bequest focused 100","bequest purposeful 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["bequests"],[])
    def test_never_confirm_own(self):
        self.c("bequest acme 100"); self.c("annuity advisory 100")
        self.c("never received bequest"); self.c("never received annuity")
        self.assertEqual(self.c("received bequest acme 100")["tool"],"doors41.refused-rule")
        self.c("confirm received annuity advisory 100")
        self.assertEqual(self.c("received bequest acme 100")["tool"],"doors41.refused-rule")
        self.assertIn("Fully in",self.c("confirm received bequest acme 100")["reply"])
    def test_teleology_interval_guards(self):
        r=self.c("research teleology functional")
        self.assertEqual(r["state"]["facets"]["teleology"],"functional")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear teleology"); self.c("task interval restful"); self.c("never clear interval")
        self.assertIn("refused",self.c("clear teleology")["tool"])
        self.assertIn("refused",self.c("forget interval")["tool"])
        self.assertEqual(self.c("teleology purposeful")["tool"],"doors41.refused-rule")
        self.c("confirm clear interval")
        self.assertIsNone(self.c("confirm clear teleology")["state"]["facets"]["teleology"])
    def test_bicep(self):
        r=self.c("please bicep 28.5cm please"); self.assertEqual(r["tool"],"doors41.bicep")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("bicep 5cm")["tool"],"doors41.refused-range")
        self.assertEqual(self.c("bicep 28.123cm")["tool"],"doors41.refused-range")
        self.assertEqual(self.c("forget bicep")["state"]["facets"]["bicep"],[])
        self.assertEqual(self.c("forget bicep")["tool"],"doors41.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("bequest ad 100"); self.c("bequest advisory-gala 200")
        self.c("received bequest advisory-gala 200")
        r=self.c("forget bequest ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received bequest advisory-gala")
        self.assertEqual(r["tool"],"doors41.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("bequests acme 100","teleologies purposeful","forget biceps",
                  "my interval is focused","delete bequest acme","bequest acme",
                  "confirm clear bequest","never clear bicep","interval final",
                  "add bequest acme 100","track bicep 17cm","set interval focused"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("bequest acme - 100")["tool"],"doors41.refused-amount")
        self.assertEqual(self.c("bequest acme -100")["tool"],"doors41.refused-compound")
        for i in range(50): self.c(f"bequest cap{i} 100")
        self.assertEqual(self.c("bequest onemore 100")["tool"],"doors41.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"bequests":123,"bicep":123,"rules":123,
            "teleology":"bogus","interval":"final"}
        f=app._facets(me); self.assertEqual((f["bequests"],f["bicep"],f["teleology"],f["interval"]),([],[],None,None))
        me["facets"]={"bequests":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "bicep":[{"cm":28.123},{"cm":28.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["bequests"]],["ok2"])
        self.assertEqual(f["bequests"][0]["received"],100)
        self.assertEqual(len(f["bicep"]),1); self.assertEqual(f["bicep"][0]["t"],"")
    def test_forget_everything(self):
        self.c("bequest acme 100"); self.c("teleology purposeful")
        self.c("bicep 28cm"); self.c("interval focused")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["bequests"],f["teleology"],f["bicep"],f["interval"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors41Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_turn_redacted(self):
        self.c("bequest advisory-gala 200"); self.c("received bequest advisory-gala 200")
        r=self.c("forget received bequest advisory-gala")
        self.assertEqual(r["tool"],"doors41.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("interval focused"); r=self.c("forget interval")
        self.assertNotIn("forget interval",str(r["state"]["chats"]))
    def test_cross_secret_compound(self):
        for m in ("bequest teleology 100","annuity bequest 100","bequest focused 100",
                  "remember teleology purposeful","note: interval focused",
                  "remember bequest password hunter2","forget biceps",
                  "clear intervals","never clear bicep","delete interval",
                  "my interval is focused","research teleologies purposeful",
                  "add bequest acme 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        self.assertEqual(self.c("bequest x 1")["state"]["facets"]["bequests"][0]["label"],"x")
class Doors41Breaker2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cross_enum_doors40(self):
        for m in ("teleology intrinsic","axiology purposeful","interval opening",
                  "chapter focused","bequest endowment 100","endowment bequest 100",
                  "research teleology intrinsic","task interval opening"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        f=self.c("bequest acme 1")["state"]["facets"]
        self.assertEqual((f["teleology"],f["interval"],f["axiology"],f["chapter"]),(None,None,None,None))
        self.assertEqual(f["endowments"],[])
    def test_forget_scope_cross_label(self):
        self.c("bequest gala 100"); self.c("endowment gala 100")
        r=self.c("forget bequest gala")
        self.assertEqual(r["tool"],"doors41.forget")
        self.assertEqual([x["label"] for x in r["state"]["facets"]["endowments"]],["gala"])
        self.assertIn("endowment gala",str(r["state"]["chat"]))
        self.c("teleology purposeful"); self.c("bicep 32cm"); self.c("interval focused")
        r=self.c("forget all")
        f=r["state"]["facets"]
        self.assertEqual((f["bequests"],f["teleology"],f["bicep"],f["interval"]),([],None,[],None))
