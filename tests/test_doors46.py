import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors46(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_commission_lifecycle(self):
        r=self.c("commission acme 4000"); self.assertEqual(r["tool"],"doors46.commission")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received commission acme 1500")["reply"])
        self.assertEqual(self.c("received commission acme 3000")["tool"],"doors46.refused-over")
        self.assertIn("Fully in",self.c("received commission acme 2500")["reply"])
        self.assertEqual(self.c("commission acme 1")["tool"],"doors46.commission-dupe")
        self.assertEqual(r["state"]["facets"]["commission_expected_total"],4000)
    def test_reserved_secret_cross(self):
        for m in ("commission gratuity 100","gratuity commission 100","commission heuristics 100",
                  "commission password-hunter2 100","commission ghp-abcdefghij 100","commission trajectories 100",
                  "commission waist 100","commission ascending 100","commission availability 100","commission allowance 100",
                  "commission rhetoric 100","commission velocity 100","commission waist 100",
                  "allowance commission 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["commissions"],[])
    def test_never_confirm_own(self):
        self.c("commission acme 100"); self.c("gratuity advisory 100")
        self.c("never received commission"); self.c("never received gratuity")
        self.assertEqual(self.c("received commission acme 100")["tool"],"doors46.refused-rule")
        self.c("confirm received gratuity advisory 100")
        self.assertEqual(self.c("received commission acme 100")["tool"],"doors46.refused-rule")
        self.assertIn("Fully in",self.c("confirm received commission acme 100")["reply"])
    def test_heuristics_trajectory_guards(self):
        r=self.c("research heuristics representativeness")
        self.assertEqual(r["state"]["facets"]["heuristics"],"representativeness")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear heuristics"); self.c("task trajectory descending"); self.c("never clear trajectory")
        self.assertIn("refused",self.c("clear heuristics")["tool"])
        self.assertIn("refused",self.c("forget trajectory")["tool"])
        self.assertEqual(self.c("heuristics availability")["tool"],"doors46.refused-rule")
        self.c("confirm clear trajectory")
        self.assertIsNone(self.c("confirm clear heuristics")["state"]["facets"]["heuristics"])
    def test_waist(self):
        r=self.c("please waist 88.5cm please"); self.assertEqual(r["tool"],"doors46.waist")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("waist 5cm")["tool"],"doors46.refused-range")
        self.assertEqual(self.c("waist 88.123cm")["tool"],"doors46.refused-range")
        self.assertEqual(self.c("forget waist")["state"]["facets"]["waist"],[])
        self.assertEqual(self.c("forget waist")["tool"],"doors46.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("commission ad 100"); self.c("commission advisory-gala 200")
        self.c("received commission advisory-gala 200")
        r=self.c("forget commission ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received commission advisory-gala")
        self.assertEqual(r["tool"],"doors46.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("commissions acme 100","heuristic availability","forget waists",
                  "my trajectory is ascending","delete commission acme","commission acme",
                  "confirm clear commission","never clear waist","trajectory final",
                  "add commission acme 100","track waist 82cm","set trajectory ascending"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("commission acme - 100")["tool"],"doors46.refused-amount")
        self.assertEqual(self.c("commission acme -100")["tool"],"doors46.refused-compound")
        for i in range(50): self.c(f"commission cap{i} 100")
        self.assertEqual(self.c("commission onemore 100")["tool"],"doors46.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"commissions":123,"waist":123,"rules":123,
            "heuristics":"bogus","trajectory":"final"}
        f=app._facets(me); self.assertEqual((f["commissions"],f["waist"],f["heuristics"],f["trajectory"]),([],[],None,None))
        me["facets"]={"commissions":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "waist":[{"cm":88.123},{"cm":88.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["commissions"]],["ok2"])
        self.assertEqual(f["commissions"][0]["received"],100)
        self.assertEqual(len(f["waist"]),1); self.assertEqual(f["waist"][0]["t"],"")
    def test_forget_everything(self):
        self.c("commission acme 100"); self.c("heuristics availability")
        self.c("waist 88cm"); self.c("trajectory ascending")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["commissions"],f["heuristics"],f["waist"],f["trajectory"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors46Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_turn_redacted(self):
        self.c("commission advisory-gala 200"); self.c("received commission advisory-gala 200")
        r=self.c("forget received commission advisory-gala")
        self.assertEqual(r["tool"],"doors46.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("trajectory ascending"); r=self.c("forget trajectory")
        self.assertNotIn("forget trajectory",str(r["state"]["chats"]))
    def test_cross_secret_compound(self):
        for m in ("commission heuristics 100","annuity commission 100","commission ascending 100",
                  "remember heuristics availability","note: trajectory ascending",
                  "remember commission password hunter2","forget waists",
                  "clear trajectories","never clear waist","delete trajectory",
                  "my trajectory is ascending","research heuristic availability",
                  "add commission acme 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        self.assertEqual(self.c("commission x 1")["state"]["facets"]["commissions"][0]["label"],"x")
class Doors46Breaker2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cross_enum_doors43(self):
        for m in ("heuristics purposeful","linguistics availability","trajectory focused",
                  "momentum ascending","commission gratuity 100","gratuity commission 100",
                  "research heuristics purposeful","task trajectory focused"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        f=self.c("commission acme 1")["state"]["facets"]
        self.assertEqual((f["heuristics"],f["trajectory"],f["linguistics"],f["momentum"]),(None,None,None,None))
        self.assertEqual(f["gratuities"],[])
    def test_forget_scope_cross_label(self):
        self.c("commission gala 100"); self.c("gratuity gala 100")
        r=self.c("forget commission gala")
        self.assertEqual(r["tool"],"doors46.forget")
        self.assertEqual([x["label"] for x in r["state"]["facets"]["gratuities"]],["gala"])
        self.assertIn("gratuity gala",str(r["state"]["chat"]))
        self.c("heuristics availability"); self.c("waist 82cm"); self.c("trajectory ascending")
        r=self.c("forget all")
        f=r["state"]["facets"]
        self.assertEqual((f["commissions"],f["heuristics"],f["waist"],f["trajectory"]),([],None,[],None))
class Doors46BreakerFix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_heuristic_remember_note_secret(self):
        for m in ("remember the heuristic availability","note the heuristic availability",
                  "remember a heuristic availability","remember that the heuristic availability",
                  "remember the heuristic password hunter2","note the heuristic password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"])
    def test_trajectories_irregular_plural(self):
        for m in ("trajectories ascending","my trajectories is ascending","clear trajectories","delete trajectories",
                  "remember trajectories ascending","note trajectories ascending","never clear trajectories",
                  "commission trajectories 100","forget trajectories"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["commissions"],[])
            self.assertIsNone(r["state"]["facets"]["trajectory"])
class Doors46BreakerFix2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_trajectory_purge_word_boundary(self):
        self.c("remember that hypertrajectory is a word"); self.c("commission trajectorysetter 100")
        self.c("trajectory ascending"); r=self.c("forget trajectory")
        self.assertIn("hypertrajectory",str(r["state"]["chat"]))
        self.assertIn("trajectorysetter",str(r["state"]["chat"]))
        self.assertNotIn("trajectory ascending",str(r["state"]["chat"]))
        self.c("trajectory descending"); r=self.c("clear trajectory")
        self.assertIn("hypertrajectory",str(r["state"]["chat"]))
        self.assertIsNone(r["state"]["facets"]["trajectory"])

class Doors46BreakerHardening(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_heuristics_waist_purge_word_boundary(self):
        self.c("journal: heuristic questions are fun")
        self.c("remember that waistroom matters")
        self.c("heuristics availability"); r=self.c("forget heuristics")
        self.assertIn("heuristic questions",str(r["state"]["chat"]))
        self.c("waist 82cm"); r=self.c("forget waist")
        self.assertIn("waistroom",str(r["state"]["chat"]))
        self.assertEqual(r["state"]["facets"]["waist"],[])
