import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors47(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_wage_lifecycle(self):
        r=self.c("wage acme 4000"); self.assertEqual(r["tool"],"doors47.wage")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received wage acme 1500")["reply"])
        self.assertEqual(self.c("received wage acme 3000")["tool"],"doors47.refused-over")
        self.assertIn("Fully in",self.c("received wage acme 2500")["reply"])
        self.assertEqual(self.c("wage acme 1")["tool"],"doors47.wage-dupe")
        self.assertEqual(r["state"]["facets"]["wage_expected_total"],4000)
    def test_reserved_secret_cross(self):
        for m in ("wage gratuity 100","gratuity wage 100","wage sampling 100",
                  "wage password-hunter2 100","wage ghp-abcdefghij 100","wage orientations 100",
                  "wage hip 100","wage widening 100","wage systematic 100","wage allowance 100",
                  "wage rhetoric 100","wage velocity 100","wage hip 100",
                  "allowance wage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["wages"],[])
    def test_never_confirm_own(self):
        self.c("wage acme 100"); self.c("gratuity advisory 100")
        self.c("never received wage"); self.c("never received gratuity")
        self.assertEqual(self.c("received wage acme 100")["tool"],"doors47.refused-rule")
        self.c("confirm received gratuity advisory 100")
        self.assertEqual(self.c("received wage acme 100")["tool"],"doors47.refused-rule")
        self.assertIn("Fully in",self.c("confirm received wage acme 100")["reply"])
    def test_sampling_orientation_guards(self):
        r=self.c("research sampling stratified")
        self.assertEqual(r["state"]["facets"]["sampling"],"stratified")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear sampling"); self.c("task orientation stabilizing"); self.c("never clear orientation")
        self.assertIn("refused",self.c("clear sampling")["tool"])
        self.assertIn("refused",self.c("forget orientation")["tool"])
        self.assertEqual(self.c("sampling systematic")["tool"],"doors47.refused-rule")
        self.c("confirm clear orientation")
        self.assertIsNone(self.c("confirm clear sampling")["state"]["facets"]["sampling"])
    def test_hip(self):
        r=self.c("please hip 92.5cm please"); self.assertEqual(r["tool"],"doors47.hip")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("hip 5cm")["tool"],"doors47.refused-range")
        self.assertEqual(self.c("hip 92.123cm")["tool"],"doors47.refused-range")
        self.assertEqual(self.c("forget hip")["state"]["facets"]["hip"],[])
        self.assertEqual(self.c("forget hip")["tool"],"doors47.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("wage ad 100"); self.c("wage advisory-gala 200")
        self.c("received wage advisory-gala 200")
        r=self.c("forget wage ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received wage advisory-gala")
        self.assertEqual(r["tool"],"doors47.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("wages acme 100","sample systematic","forget hips",
                  "my orientation is widening","delete wage acme","wage acme",
                  "confirm clear wage","never clear hip","orientation final",
                  "add wage acme 100","track hip 92cm","set orientation widening"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("wage acme - 100")["tool"],"doors47.refused-amount")
        self.assertEqual(self.c("wage acme -100")["tool"],"doors47.refused-compound")
        for i in range(50): self.c(f"wage cap{i} 100")
        self.assertEqual(self.c("wage onemore 100")["tool"],"doors47.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"wages":123,"hip":123,"rules":123,
            "sampling":"bogus","orientation":"final"}
        f=app._facets(me); self.assertEqual((f["wages"],f["hip"],f["sampling"],f["orientation"]),([],[],None,None))
        me["facets"]={"wages":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "hip":[{"cm":92.123},{"cm":92.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["wages"]],["ok2"])
        self.assertEqual(f["wages"][0]["received"],100)
        self.assertEqual(len(f["hip"]),1); self.assertEqual(f["hip"][0]["t"],"")
    def test_forget_everything(self):
        self.c("wage acme 100"); self.c("sampling systematic")
        self.c("hip 92cm"); self.c("orientation widening")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["wages"],f["sampling"],f["hip"],f["orientation"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors47Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_turn_redacted(self):
        self.c("wage advisory-gala 200"); self.c("received wage advisory-gala 200")
        r=self.c("forget received wage advisory-gala")
        self.assertEqual(r["tool"],"doors47.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("orientation widening"); r=self.c("forget orientation")
        self.assertNotIn("forget orientation",str(r["state"]["chats"]))
    def test_cross_secret_compound(self):
        for m in ("wage sampling 100","annuity wage 100","wage widening 100",
                  "remember sampling systematic","note: orientation widening",
                  "remember wage password hunter2","forget hips",
                  "clear orientations","never clear hip","delete orientation",
                  "my orientation is widening","research sample systematic",
                  "add wage acme 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        self.assertEqual(self.c("wage x 1")["state"]["facets"]["wages"][0]["label"],"x")
class Doors47Breaker2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cross_enum_doors43(self):
        for m in ("sampling purposeful","linguistics systematic","orientation focused",
                  "momentum widening","wage gratuity 100","gratuity wage 100",
                  "research sampling purposeful","task orientation focused"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        f=self.c("wage acme 1")["state"]["facets"]
        self.assertEqual((f["sampling"],f["orientation"],f["linguistics"],f["momentum"]),(None,None,None,None))
        self.assertEqual(f["gratuities"],[])
    def test_forget_scope_cross_label(self):
        self.c("wage gala 100"); self.c("gratuity gala 100")
        r=self.c("forget wage gala")
        self.assertEqual(r["tool"],"doors47.forget")
        self.assertEqual([x["label"] for x in r["state"]["facets"]["gratuities"]],["gala"])
        self.assertIn("gratuity gala",str(r["state"]["chat"]))
        self.c("sampling systematic"); self.c("hip 92cm"); self.c("orientation widening")
        r=self.c("forget all")
        f=r["state"]["facets"]
        self.assertEqual((f["wages"],f["sampling"],f["hip"],f["orientation"]),([],None,[],None))
class Doors47BreakerFix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_sample_remember_note_secret(self):
        for m in ("remember the sample systematic","note the sample systematic",
                  "remember a sample systematic","remember that the sample systematic",
                  "remember the sample password hunter2","note the sample password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"])
    def test_orientations_irregular_plural(self):
        for m in ("orientations widening","my orientations is widening","clear orientations","delete orientations",
                  "remember orientations widening","note orientations widening","never clear orientations",
                  "wage orientations 100","forget orientations"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["wages"],[])
            self.assertIsNone(r["state"]["facets"]["orientation"])
class Doors47BreakerFix2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_orientation_purge_word_boundary(self):
        self.c("remember that hyperorientation is a word"); self.c("wage orientationsetter 100")
        self.c("orientation widening"); r=self.c("forget orientation")
        self.assertIn("hyperorientation",str(r["state"]["chat"]))
        self.assertIn("orientationsetter",str(r["state"]["chat"]))
        self.assertNotIn("orientation widening",str(r["state"]["chat"]))
        self.c("orientation stabilizing"); r=self.c("clear orientation")
        self.assertIn("hyperorientation",str(r["state"]["chat"]))
        self.assertIsNone(r["state"]["facets"]["orientation"])

class Doors47BreakerHardening(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_sampling_hip_purge_word_boundary(self):
        self.c("journal: sample questions are fun")
        self.c("remember that hiproom matters")
        self.c("sampling systematic"); r=self.c("forget sampling")
        self.assertIn("sample questions",str(r["state"]["chat"]))
        self.c("hip 92cm"); r=self.c("forget hip")
        self.assertIn("hiproom",str(r["state"]["chat"]))
        self.assertEqual(r["state"]["facets"]["hip"],[])

class Doors47BreakerFix3(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_samples_plural_guarded(self):
        for m in ("remember samples password hunter2","note samples password hunter2",
                  "remember the samples systematic","never clear samples","forget samples",
                  "wage samples 100","wage samplings 100","commission samples 100",
                  "samples systematic","clear samples","my samples is systematic"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["wages"],[],m)
