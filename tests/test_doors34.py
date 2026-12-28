import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors34(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_bursary_lifecycle_partial_over(self):
        r=self.c("bursary travel 2000"); self.assertEqual(r["tool"],"doors34.bursary")
        self.assertIn("not cash",r["reply"])
        r=self.c("received bursary travel 500"); self.assertIn("partial",r["reply"])
        r=self.c("received bursary travel 2000"); self.assertEqual(r["tool"],"doors34.refused-over")
        r=self.c("received bursary travel 1500"); self.assertIn("Fully in",r["reply"])
        f=r["state"]["facets"]; self.assertEqual(f["bursary_expected_total"],0)
    def test_reserved_labels_refused_not_vanish(self):  # breaker 1+2
        for lab in ("prize","voucher","coupon","award","bursary"):
            r=self.c(f"bursary {lab} 1000")
            self.assertEqual(r["tool"],"doors34.refused-reserved",lab)
            self.assertEqual(r["state"]["facets"]["bursaries"],[])
    def test_forget_received_bursary(self):  # breaker 3
        self.c("bursary travel 2000"); self.c("received bursary travel 2000")
        r=self.c("forget received bursary travel")
        self.assertEqual(r["tool"],"doors34.forget")
        self.assertEqual(r["state"]["facets"]["bursaries"],[])
    def test_confirm_bypass_never_received(self):  # breaker 4
        self.c("bursary travel 2000"); self.c("never received")
        r=self.c("confirm bursary received bursary travel 2000")
        self.assertNotIn("received (",r["reply"])
        self.assertEqual(r["state"]["facets"]["bursaries"][0]["received"],0)
        r=self.c("received bursary travel 2000")
        self.assertEqual(r["tool"],"doors34.refused-rule")
        r=self.c("confirm received bursary travel 2000")
        self.assertIn("Fully in",r["reply"])
    def test_lineage_and_clear_guard(self):
        r=self.c("research lineage documented")
        self.assertEqual(r["state"]["facets"]["lineage"],"documented")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear lineage")
        r=self.c("clear lineage"); self.assertEqual(r["tool"],"doors34.refused-rule")
        r=self.c("confirm clear posture")  # wrong-facet confirm must not clear lineage
        self.assertEqual(r["state"]["facets"]["lineage"],"documented")
        r=self.c("confirm clear lineage")
        self.assertIsNone(r["state"]["facets"]["lineage"])
    def test_heel_range_decimals(self):
        r=self.c("heel 30.25cm"); self.assertEqual(r["tool"],"doors34.heel")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("heel 10cm")["tool"],"doors34.refused-range")
        self.assertEqual(self.c("heel 30.123cm")["tool"],"doors34.refused-range")
    def test_posture_please_suffix(self):  # breaker 5 residual fixed
        r=self.c("task posture seated please")
        self.assertEqual(r["tool"],"doors34.posture")
        self.assertEqual(r["state"]["facets"]["posture"],"seated")
        self.assertIn("seated-first",r["state"]["facets"]["next_move"] or r["reply"])
    def test_sanitize_drops_bad_rows(self):
        me=app._blank(); me["facets"]={"bursaries":[
            {"label":"prize","amount":5,"received":0},
            {"label":"travel","amount":5,"received":99},
            {"label":"travel","amount":5,"received":5}],
            "lineage":"bogus","heel":[{"cm":999},{"cm":30}],
            "posture":"flying","rules":["evil"]}
        f=app._facet_surface(me)
        self.assertEqual(len(f["bursaries"]),1); self.assertIsNone(f["lineage"])
        self.assertEqual(len(f["heel"]),1); self.assertIsNone(f["posture"])
        self.assertEqual(f["rules"],[])
    def test_unknown_received_and_dupe(self):
        self.assertEqual(self.c("received bursary ghost 5")["tool"],"doors34.refused-unknown")
        self.c("bursary travel 100")
        self.assertEqual(self.c("bursary travel 100")["tool"],"doors34.bursary-dupe")
    def test_forget_everything_clears_facets(self):
        self.c("bursary travel 100"); self.c("posture seated")
        r=self.c("forget everything about me")
        self.assertEqual(r["state"]["facets"]["bursaries"],[])
        self.assertIsNone(r["state"]["facets"]["posture"])
if __name__=="__main__": unittest.main()

class Doors34Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_sanitize_junk_no_crash_no_leak(self):
        me=app._blank(); me["facets"]={"bursaries":123,"heel":123,"rules":123,
            "lineage":None,"posture":None}
        self.assertEqual(app._facet_surface(me)["bursaries"],[])
        me["facets"]={"bursaries":[{"id":"ghp_"+"A"*30,"label":"travel",
            "amount":float("nan"),"received":0,"t":"api_key is hunter2secret"},
            {"label":"travel","amount":100,"received":200,"t":"x"},
            {"label":"travel","amount":100,"received":0}],
            "heel":[{"cm":30,"t":"password is hunter2secret"}],
            "rules":["never-received"]*5}
        f=app._facet_surface(me)
        self.assertEqual(len(f["bursaries"]),1)
        self.assertEqual(f["bursaries"][0]["received"],100)  # clamped not vanished
        self.assertNotIn("ghp_",str(f)); self.assertNotIn("hunter2",str(f))
        self.assertEqual(f["rules"],["never-received"])
    def test_reserved_and_secret_token_boundary(self):
        for m in ("bursary -prize 100","bursary grant-fund 100",
                  "bursary travel prize 100","bursary api-key-is-hunter2 100"):
            r=self.c(m); self.assertNotEqual(r["tool"],"doors34.bursary",m)
            self.assertEqual(r["state"]["facets"]["bursaries"],[])
    def test_unknown_facet_forms_refused(self):
        for m in ("bursary travel","lineage verified","heel 30","posture flying"):
            self.assertEqual(self.c(m)["tool"],"doors34.refused-compound",m)
    def test_forget_purges_chat_and_heel_delete(self):
        self.c("bursary secretlabel 777"); self.c("received bursary secretlabel 777")
        r=self.c("forget received bursary secretlabel")
        self.assertNotIn("secretlabel",str(r["state"]["chat"]))
        self.c("heel 30cm"); r=self.c("forget heel")
        self.assertEqual(r["state"]["facets"]["heel"],[])
    def test_amount_hygiene(self):
        self.assertNotEqual(self.c("bursary d 1,,,,")["tool"],"doors34.bursary")
        self.c("bursary travel 100")
        self.assertEqual(self.c("received bursary travel 0")["tool"],
                         "doors34.refused-amount")
