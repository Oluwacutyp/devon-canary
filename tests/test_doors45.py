import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors45(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_allowance_lifecycle(self):
        r=self.c("allowance acme 4000"); self.assertEqual(r["tool"],"doors45.allowance")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received allowance acme 1500")["reply"])
        self.assertEqual(self.c("received allowance acme 3000")["tool"],"doors45.refused-over")
        self.assertIn("Fully in",self.c("received allowance acme 2500")["reply"])
        self.assertEqual(self.c("allowance acme 1")["tool"],"doors45.allowance-dupe")
        self.assertEqual(r["state"]["facets"]["allowance_expected_total"],4000)
    def test_reserved_secret_cross(self):
        for m in ("allowance gratuity 100","gratuity allowance 100","allowance rhetoric 100",
                  "allowance password-hunter2 100","allowance ghp-abcdefghij 100","allowance velocities 100",
                  "allowance elbow 100","allowance accelerating 100","allowance ethos 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["allowances"],[])
    def test_never_confirm_own(self):
        self.c("allowance acme 100"); self.c("gratuity advisory 100")
        self.c("never received allowance"); self.c("never received gratuity")
        self.assertEqual(self.c("received allowance acme 100")["tool"],"doors45.refused-rule")
        self.c("confirm received gratuity advisory 100")
        self.assertEqual(self.c("received allowance acme 100")["tool"],"doors45.refused-rule")
        self.assertIn("Fully in",self.c("confirm received allowance acme 100")["reply"])
    def test_rhetoric_velocity_guards(self):
        r=self.c("research rhetoric pathos")
        self.assertEqual(r["state"]["facets"]["rhetoric"],"pathos")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear rhetoric"); self.c("task velocity braking"); self.c("never clear velocity")
        self.assertIn("refused",self.c("clear rhetoric")["tool"])
        self.assertIn("refused",self.c("forget velocity")["tool"])
        self.assertEqual(self.c("rhetoric ethos")["tool"],"doors45.refused-rule")
        self.c("confirm clear velocity")
        self.assertIsNone(self.c("confirm clear rhetoric")["state"]["facets"]["rhetoric"])
    def test_elbow(self):
        r=self.c("please elbow 38.5cm please"); self.assertEqual(r["tool"],"doors45.elbow")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("elbow 5cm")["tool"],"doors45.refused-range")
        self.assertEqual(self.c("elbow 38.123cm")["tool"],"doors45.refused-range")
        self.assertEqual(self.c("forget elbow")["state"]["facets"]["elbow"],[])
        self.assertEqual(self.c("forget elbow")["tool"],"doors45.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("allowance ad 100"); self.c("allowance advisory-gala 200")
        self.c("received allowance advisory-gala 200")
        r=self.c("forget allowance ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received allowance advisory-gala")
        self.assertEqual(r["tool"],"doors45.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("allowances acme 100","rhetorical ethos","forget elbows",
                  "my velocity is accelerating","delete allowance acme","allowance acme",
                  "confirm clear allowance","never clear elbow","velocity final",
                  "add allowance acme 100","track elbow 42cm","set velocity accelerating"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("allowance acme - 100")["tool"],"doors45.refused-amount")
        self.assertEqual(self.c("allowance acme -100")["tool"],"doors45.refused-compound")
        for i in range(50): self.c(f"allowance cap{i} 100")
        self.assertEqual(self.c("allowance onemore 100")["tool"],"doors45.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"allowances":123,"elbow":123,"rules":123,
            "rhetoric":"bogus","velocity":"final"}
        f=app._facets(me); self.assertEqual((f["allowances"],f["elbow"],f["rhetoric"],f["velocity"]),([],[],None,None))
        me["facets"]={"allowances":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "elbow":[{"cm":38.123},{"cm":38.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["allowances"]],["ok2"])
        self.assertEqual(f["allowances"][0]["received"],100)
        self.assertEqual(len(f["elbow"]),1); self.assertEqual(f["elbow"][0]["t"],"")
    def test_forget_everything(self):
        self.c("allowance acme 100"); self.c("rhetoric ethos")
        self.c("elbow 38cm"); self.c("velocity accelerating")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["allowances"],f["rhetoric"],f["elbow"],f["velocity"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors45Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_turn_redacted(self):
        self.c("allowance advisory-gala 200"); self.c("received allowance advisory-gala 200")
        r=self.c("forget received allowance advisory-gala")
        self.assertEqual(r["tool"],"doors45.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("velocity accelerating"); r=self.c("forget velocity")
        self.assertNotIn("forget velocity",str(r["state"]["chats"]))
    def test_cross_secret_compound(self):
        for m in ("allowance rhetoric 100","annuity allowance 100","allowance accelerating 100",
                  "remember rhetoric ethos","note: velocity accelerating",
                  "remember allowance password hunter2","forget elbows",
                  "clear velocities","never clear elbow","delete velocity",
                  "my velocity is accelerating","research rhetorical ethos",
                  "add allowance acme 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        self.assertEqual(self.c("allowance x 1")["state"]["facets"]["allowances"][0]["label"],"x")
class Doors45Breaker2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cross_enum_doors43(self):
        for m in ("rhetoric purposeful","linguistics ethos","velocity focused",
                  "momentum accelerating","allowance gratuity 100","gratuity allowance 100",
                  "research rhetoric purposeful","task velocity focused"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        f=self.c("allowance acme 1")["state"]["facets"]
        self.assertEqual((f["rhetoric"],f["velocity"],f["linguistics"],f["momentum"]),(None,None,None,None))
        self.assertEqual(f["gratuities"],[])
    def test_forget_scope_cross_label(self):
        self.c("allowance gala 100"); self.c("gratuity gala 100")
        r=self.c("forget allowance gala")
        self.assertEqual(r["tool"],"doors45.forget")
        self.assertEqual([x["label"] for x in r["state"]["facets"]["gratuities"]],["gala"])
        self.assertIn("gratuity gala",str(r["state"]["chat"]))
        self.c("rhetoric ethos"); self.c("elbow 32cm"); self.c("velocity accelerating")
        r=self.c("forget all")
        f=r["state"]["facets"]
        self.assertEqual((f["allowances"],f["rhetoric"],f["elbow"],f["velocity"]),([],None,[],None))
class Doors45BreakerFix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_rhetorical_remember_note_secret(self):
        for m in ("remember the rhetorical ethos","note the rhetorical ethos",
                  "remember a rhetorical ethos","remember that the rhetorical ethos",
                  "remember the rhetorical password hunter2","note the rhetorical password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"])
    def test_velocities_irregular_plural(self):
        for m in ("velocities accelerating","my velocities is accelerating","clear velocities","delete velocities",
                  "remember velocities accelerating","note velocities accelerating","never clear velocities",
                  "allowance velocities 100","forget velocities"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["allowances"],[])
            self.assertIsNone(r["state"]["facets"]["velocity"])
class Doors45BreakerFix2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_velocity_purge_word_boundary(self):
        self.c("remember that hypervelocity is a word"); self.c("allowance velocitysetter 100")
        self.c("velocity accelerating"); r=self.c("forget velocity")
        self.assertIn("hypervelocity",str(r["state"]["chat"]))
        self.assertIn("velocitysetter",str(r["state"]["chat"]))
        self.assertNotIn("velocity accelerating",str(r["state"]["chat"]))
        self.c("velocity braking"); r=self.c("clear velocity")
        self.assertIn("hypervelocity",str(r["state"]["chat"]))
        self.assertIsNone(r["state"]["facets"]["velocity"])

class Doors45BreakerHardening(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_rhetoric_elbow_purge_word_boundary(self):
        self.c("journal: rhetorical questions are fun")
        self.c("remember that elbowroom matters")
        self.c("rhetoric ethos"); r=self.c("forget rhetoric")
        self.assertIn("rhetorical questions",str(r["state"]["chat"]))
        self.c("elbow 32cm"); r=self.c("forget elbow")
        self.assertIn("elbowroom",str(r["state"]["chat"]))
        self.assertEqual(r["state"]["facets"]["elbow"],[])
