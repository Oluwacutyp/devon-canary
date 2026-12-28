import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors35(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_honorarium_lifecycle(self):
        r=self.c("honorarium keynote 3000"); self.assertEqual(r["tool"],"doors35.honorarium")
        self.assertIn("not cash",r["reply"])
        r=self.c("received honorarium keynote 1000"); self.assertIn("partial",r["reply"])
        self.assertEqual(self.c("received honorarium keynote 3000")["tool"],"doors35.refused-over")
        r=self.c("received honorarium keynote 2000"); self.assertIn("Fully in",r["reply"])
        self.assertEqual(r["state"]["facets"]["honorarium_expected_total"],0)
    def test_reserved_cross_kind(self):
        for m in ("honorarium bursary 100","honorarium prize 100","bursary honorarium 100",
                  "honorarium grant-fund 100","honorarium api-key-is-hunter2 100"):
            r=self.c(m); self.assertNotIn(r["tool"],("doors35.honorarium","doors34.bursary"),m)
            self.assertEqual(r["state"]["facets"]["honoraria"],[])
            self.assertEqual(r["state"]["facets"]["bursaries"],[])
    def test_never_confirm_own_rule_only(self):
        self.c("honorarium keynote 100"); self.c("bursary travel 100")
        self.c("never received honorarium"); self.c("never received")
        self.assertEqual(self.c("received honorarium keynote 100")["tool"],"doors35.refused-rule")
        # confirm for bursary must not unlock honorarium and vice versa
        r=self.c("confirm received bursary travel 100"); self.assertIn("Fully in",r["reply"])
        self.assertEqual(self.c("received honorarium keynote 100")["tool"],"doors35.refused-rule")
        r=self.c("confirm received honorarium keynote 100"); self.assertIn("Fully in",r["reply"])
    def test_methodology_clear_guard(self):
        r=self.c("research methodology qualitative")
        self.assertEqual(r["state"]["facets"]["methodology"],"qualitative")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear methodology")
        self.assertEqual(self.c("clear methodology")["tool"],"doors34.refused-rule")
        r=self.c("confirm clear tempo")
        self.assertEqual(r["state"]["facets"]["methodology"],"qualitative")
        r=self.c("confirm clear methodology")
        self.assertIsNone(r["state"]["facets"]["methodology"])
    def test_instep_range_decimals(self):
        r=self.c("instep 25.5cm"); self.assertEqual(r["tool"],"doors35.instep")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("instep 5cm")["tool"],"doors35.refused-range")
        self.assertEqual(self.c("instep 25.123cm")["tool"],"doors35.refused-range")
        r=self.c("forget instep"); self.assertEqual(r["state"]["facets"]["instep"],[])
    def test_tempo_please_and_clear(self):
        r=self.c("task tempo steady please"); self.assertEqual(r["tool"],"doors35.tempo")
        self.assertIn("steady-first",r["state"]["facets"]["next_move"] or r["reply"])
        self.c("never clear tempo")
        self.assertEqual(self.c("clear tempo")["tool"],"doors34.refused-rule")
        r=self.c("confirm clear tempo"); self.assertIsNone(r["state"]["facets"]["tempo"])
    def test_forget_received_honorarium_purges(self):
        self.c("honorarium secretlabel 777"); self.c("received honorarium secretlabel 777")
        r=self.c("forget received honorarium secretlabel")
        self.assertEqual(r["tool"],"doors35.forget")
        self.assertNotIn("secretlabel",str(r["state"]["chat"]))
        self.assertEqual(r["state"]["facets"]["honoraria"],[])
    def test_sanitize_junk(self):
        me=app._blank(); me["facets"]={"honoraria":123,"instep":123,"rules":123,
            "methodology":"bogus","tempo":"fast"}
        f=app._facet_surface(me)
        self.assertEqual(f["honoraria"],[]); self.assertIsNone(f["methodology"])
        self.assertIsNone(f["tempo"])
        me["facets"]={"honoraria":[{"id":"ghp_"+"A"*30,"label":"keynote",
            "amount":100,"received":200,"t":"api_key is hunter2secret"},
            {"label":"keynote","amount":100,"received":0},
            {"label":"bursary","amount":5,"received":0}],
            "instep":[{"cm":999},{"cm":25,"t":"password is hunter2secret"}],
            "rules":["never-received-honorarium"]*3}
        f=app._facet_surface(me)
        self.assertEqual(len(f["honoraria"]),1)
        self.assertEqual(f["honoraria"][0]["received"],100)
        self.assertNotIn("ghp_",str(f)); self.assertNotIn("hunter2",str(f))
        self.assertEqual(f["rules"],["never-received-honorarium"])
    def test_unknown_compound_refused(self):
        for m in ("honorarium keynote","methodology verified","instep 25","tempo fast",
                  "confirm honorarium received honorarium keynote 100"):
            self.assertEqual(self.c(m)["tool"],"doors34.refused-compound",m)
    def test_forget_everything_clears(self):
        self.c("honorarium keynote 100"); self.c("tempo brisk"); self.c("instep 25cm")
        self.c("methodology mixed")
        r=self.c("forget everything about me")
        f=r["state"]["facets"]
        self.assertEqual(f["honoraria"],[]); self.assertIsNone(f["tempo"])
        self.assertEqual(f["instep"],[]); self.assertIsNone(f["methodology"])
if __name__=="__main__": unittest.main()

class Doors35Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_secret_labels_refused_not_stored(self):
        for lab in ("private-key-is-hunter2","api-keys-is-hunter2",
                    "tokens-is-hunter2","ghp-"+"a"*30):
            r=self.c(f"honorarium {lab} 100")
            self.assertNotEqual(r["tool"],"doors35.honorarium",lab)
            self.assertNotIn("hunter2",str(r["state"]["chat"]))
            self.assertNotIn("hunter2",r["reply"])
    def test_forget_respects_never_clear_and_purges(self):
        self.c("methodology mixed"); self.c("never clear methodology")
        self.assertEqual(self.c("forget methodology")["tool"],"doors35.refused-rule")
        self.c("confirm clear methodology"); self.c("instep 25cm")
        r=self.c("forget instep")
        self.assertNotIn("25cm",str(r["state"]["chat"]))
    def test_please_prefix_and_everything(self):
        self.c("tempo brisk")
        r=self.c("please clear tempo"); self.assertIsNone(r["state"]["facets"]["tempo"])
        self.c("honorarium keynote 100")
        r=self.c("forget everything about me please")
        self.assertEqual(r["state"]["facets"]["honoraria"],[])
    def test_hyphen_label_one_row_and_plural_reserved(self):
        self.c("honorarium keynote gala 200")
        r=self.c("honorarium keynote-gala 100")
        self.assertEqual(r["tool"],"doors35.honorarium-dupe")
        self.assertEqual(len(r["state"]["facets"]["honoraria"]),1)
        for lab in ("bursaries","prizes","please"):
            self.assertNotEqual(self.c(f"honorarium {lab} 100")["tool"],
                                "doors35.honorarium",lab)
    def test_amount_reason_and_sanitize_t(self):
        self.assertEqual(self.c("honorarium keynote 0")["tool"],
                         "doors35.refused-amount")
        me=app._blank(); me["facets"]={"honoraria":[
            {"label":"keynote","amount":100,"received":0,
             "t":"api-key-is-hunter2secret"},
            {"label":None,"amount":5,"received":0},
            {"label":"gala","amount":100.5,"received":0}],
            "instep":[{"cm":25.123},{"cm":25,"t":{"password":"hunter2"}}]}
        f=app._facet_surface(me)
        self.assertEqual(len(f["honoraria"]),1)
        self.assertNotIn("hunter2",str(f)); self.assertEqual(len(f["instep"]),1)
