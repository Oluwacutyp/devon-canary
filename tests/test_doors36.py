import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors36(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_retainer_lifecycle(self):
        r=self.c("retainer advisory 4000"); self.assertEqual(r["tool"],"doors36.retainer")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received retainer advisory 1500")["reply"])
        self.assertEqual(self.c("received retainer advisory 3000")["tool"],"doors36.refused-over")
        r=self.c("received retainer advisory 2500"); self.assertIn("Fully in",r["reply"])
        self.assertEqual(r["state"]["facets"]["retainer_expected_total"],0)
    def test_reserved_cross_kind(self):
        for m in ("retainer bursary 100","retainer honorarium 100","bursary retainer 100",
                  "honorarium retainer 100","retainer paradigm 100","retainer api-key-is-hunter2 100"):
            r=self.c(m); self.assertNotIn(r["tool"],("doors36.retainer","doors35.honorarium","doors34.bursary"),m)
            self.assertEqual(r["state"]["facets"]["retainers"],[])
    def test_never_confirm_own_rule_only(self):
        self.c("retainer advisory 100"); self.c("honorarium keynote 100")
        self.c("never received retainer"); self.c("never received honorarium")
        self.assertEqual(self.c("received retainer advisory 100")["tool"],"doors36.refused-rule")
        self.c("confirm received honorarium keynote 100")
        self.assertEqual(self.c("received retainer advisory 100")["tool"],"doors36.refused-rule")
        self.assertIn("Fully in",self.c("confirm received retainer advisory 100")["reply"])
    def test_paradigm_clear_guard(self):
        r=self.c("research paradigm interpretivist")
        self.assertEqual(r["state"]["facets"]["paradigm"],"interpretivist")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear paradigm")
        self.assertEqual(self.c("clear paradigm")["tool"],"doors34.refused-rule")
        self.assertEqual(self.c("forget paradigm")["tool"],"doors35.refused-rule")
        self.c("confirm clear cadence")
        self.assertEqual(self.c("confirm clear paradigm")["state"]["facets"]["paradigm"],None)
    def test_ankle_range_decimals(self):
        r=self.c("ankle 22.5cm"); self.assertEqual(r["tool"],"doors36.ankle")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("ankle 5cm")["tool"],"doors36.refused-range")
        self.assertEqual(self.c("ankle 22.123cm")["tool"],"doors36.refused-range")
        self.assertEqual(self.c("forget ankle")["state"]["facets"]["ankle"],[])
    def test_cadence_please_clear(self):
        r=self.c("please task cadence weekly please"); self.assertEqual(r["tool"],"doors36.cadence")
        self.c("never clear cadence")
        self.assertEqual(self.c("clear cadence")["tool"],"doors34.refused-rule")
        self.assertIsNone(self.c("confirm clear cadence")["state"]["facets"]["cadence"])
    def test_forget_received_retainer_purges(self):
        self.c("retainer secretlabel 777"); self.c("received retainer secretlabel 777")
        r=self.c("forget received retainer secretlabel")
        self.assertEqual(r["tool"],"doors36.forget")
        self.assertNotIn("secretlabel",str(r["state"]["chat"]))
        self.assertEqual(r["state"]["facets"]["retainers"],[])
    def test_sanitize_junk(self):
        me=app._blank(); me["facets"]={"retainers":123,"ankle":123,"rules":123,
            "paradigm":"bogus","cadence":"hourly"}
        f=app._facets(me); self.assertEqual((f["retainers"],f["ankle"],f["paradigm"],f["cadence"]),([],[],None,None))
        me["facets"]={"retainers":[{"label":"api key is hunter2","amount":100,"received":0,"t":"ghp_123456789012"},
            {"label":"ok","amount":100.5,"received":0},{"label":"ok2","amount":100,"received":500}],
            "ankle":[{"cm":22.123},{"cm":22.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["retainers"]],["ok2"])
        self.assertEqual(f["retainers"][0]["received"],100)  # clamp
        self.assertEqual(len(f["ankle"]),1); self.assertEqual(f["ankle"][0]["t"],"")
    def test_compound_refused(self):
        for m in ("retainer advisory","paradigm positivist extra","ankle big","cadence sometimes",
                  "confirm clear retainer","never clear ankle"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
    def test_forget_everything_clears36(self):
        self.c("retainer advisory 100"); self.c("paradigm pragmatic")
        self.c("ankle 22cm"); self.c("cadence daily")
        r=self.c("forget everything about me")
        f=r["state"]["facets"]
        self.assertEqual((f["retainers"],f["paradigm"],f["ankle"],f["cadence"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors36Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_plural_compound_refused(self):
        for m in ("retainers advisory 100","paradigms pragmatic","forget ankles",
                  "my cadence is daily","delete retainer advisory"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_forget_everything_please_punct(self):
        self.c("retainer advisory 100"); self.c("cadence daily")
        r=self.c("please forget everything about me!")
        self.assertEqual(r["state"]["facets"]["retainers"],[])
        self.assertIsNone(r["state"]["facets"]["cadence"])
    def test_secret_no_is_and_plural_labels(self):
        for m in ("retainer honorariums 100","retainer insteps 100",
                  "retainer api-key-hunter2 100","retainer password-hunter2 100",
                  "retainer ghp-abcdefghij 100"):
            r=self.c(m); self.assertEqual(r["tool"],"doors36.refused-reserved",m)
            self.assertEqual(r["state"]["facets"]["retainers"],[])
    def test_cap_and_negative_and_scoped_purge(self):
        self.assertEqual(self.c("retainer advisory - 100")["tool"],"doors36.refused-amount")
        self.c("retainer ad 100"); self.c("retainer advisory 200")
        r=self.c("forget retainer ad")
        self.assertIn("retainer advisory 200",str(r["state"]["chat"]))
        for i in range(49): self.c(f"retainer cap{i} 100")
        self.assertEqual(self.c("retainer onemore 100")["tool"],"doors36.refused-cap")
    def test_forget_hyphen_title_and_empty_kind(self):
        self.c("retainer keynote-gala 777")
        r=self.c("forget retainer keynote-gala")
        self.assertNotIn("keynote",str(r["state"]["chats"]))
        self.assertEqual(self.c("forget ankle")["tool"],"doors36.forget-miss")
