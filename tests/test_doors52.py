import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors52(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_remittance_lifecycle(self):
        r=self.c("remittance acme 4000"); self.assertEqual(r["tool"],"doors52.remittance")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received remittance acme 1500")["reply"])
        self.assertEqual(self.c("received remittance acme 3000")["tool"],"doors52.refused-over")
        self.assertIn("Fully in",self.c("received remittance acme 2500")["reply"])
        self.assertEqual(self.c("remittance acme 1")["tool"],"doors52.remittance-dupe")
        self.assertEqual(r["state"]["facets"]["remittance_expected_total"],4000)
    def test_reserved_secret_choose(self):
        for m in ("remittance perquisite 100","perquisite remittance 100","remittance philology 100",
                  "remittance password-hunter2 100","remittance ghp-abcdefghij 100","remittance crossroads 100",
                  "remittance clavicle 100","remittance choosing 100","remittance textual 100","remittance pragmatics 100",
                  "remittance sternum 100","remittance threshold 100","allowance remittance 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["remittances"],[])
    def test_never_confirm_own(self):
        self.c("remittance acme 100"); self.c("perquisite acme 100")
        self.c("never received remittance"); self.c("never received perquisite")
        self.assertEqual(self.c("received remittance acme 100")["tool"],"doors52.refused-rule")
        self.c("confirm received perquisite acme 100")
        self.assertEqual(self.c("received remittance acme 100")["tool"],"doors52.refused-rule")
        self.assertIn("Fully in",self.c("confirm received remittance acme 100")["reply"])
    def test_philology_crossroads_guards(self):
        r=self.c("research philology comparative")
        self.assertEqual(r["state"]["facets"]["philology"],"comparative")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear philology"); self.c("task crossroads turning"); self.c("never clear crossroads")
        self.assertIn("refused",self.c("clear philology")["tool"])
        self.assertIn("refused",self.c("forget crossroads")["tool"])
        self.assertEqual(self.c("philology textual")["tool"],"doors52.refused-rule")
        self.c("confirm clear crossroads")
        self.assertIsNone(self.c("confirm clear philology")["state"]["facets"]["philology"])
    def test_clavicle(self):
        r=self.c("please clavicle 15.5cm please"); self.assertEqual(r["tool"],"doors52.clavicle")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("clavicle 5cm")["tool"],"doors52.refused-range")
        self.assertEqual(self.c("clavicle 15.123cm")["tool"],"doors52.refused-range")
        self.assertEqual(self.c("forget clavicle")["state"]["facets"]["clavicle"],[])
        self.assertEqual(self.c("forget clavicle")["tool"],"doors52.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("remittance ad 100"); self.c("remittance advisory-gala 200")
        self.c("received remittance advisory-gala 200")
        r=self.c("forget remittance ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received remittance advisory-gala")
        self.assertEqual(r["tool"],"doors52.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("remittances acme 100","philological textual","forget clavicles",
                  "my crossroads is choosing","delete remittance acme","remittance acme",
                  "confirm clear remittance","never clear clavicle","crossroads final",
                  "add remittance acme 100","track clavicle 15cm","set crossroads choosing"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("remittance acme - 100")["tool"],"doors52.refused-amount")
        self.assertEqual(self.c("remittance acme -100")["tool"],"doors52.refused-compound")
        for i in range(50): self.c(f"remittance cap{i} 100")
        self.assertEqual(self.c("remittance onemore 100")["tool"],"doors52.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"remittances":123,"clavicle":123,"rules":123,
            "philology":"bogus","crossroads":"final"}
        f=app._facets(me); self.assertEqual((f["remittances"],f["clavicle"],f["philology"],f["crossroads"]),([],[],None,None))
        me["facets"]={"remittances":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "clavicle":[{"cm":18.123},{"cm":18.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["remittances"]],["ok2"])
        self.assertEqual(f["remittances"][0]["received"],100)
        self.assertEqual(len(f["clavicle"]),1); self.assertEqual(f["clavicle"][0]["t"],"")
    def test_forget_everything(self):
        self.c("remittance acme 100"); self.c("philology textual")
        self.c("clavicle 15cm"); self.c("crossroads choosing")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["remittances"],f["philology"],f["clavicle"],f["crossroads"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors52Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_turn_redacted(self):
        self.c("remittance advisory-gala 200"); self.c("received remittance advisory-gala 200")
        r=self.c("forget received remittance advisory-gala")
        self.assertEqual(r["tool"],"doors52.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("crossroads choosing"); r=self.c("forget crossroads")
        self.assertNotIn("forget crossroads",str(r["state"]["chats"]))
    def test_choose_secret_compound(self):
        for m in ("remittance philology 100","perquisite remittance 100","remittance choosing 100",
                  "remember philology textual","note: crossroads choosing",
                  "remember remittance password hunter2","forget clavicles",
                  "clear crossroad","never clear clavicle","delete crossroads",
                  "my crossroads is choosing","research philological textual",
                  "add remittance acme 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        self.assertEqual(self.c("remittance x 1")["state"]["facets"]["remittances"][0]["label"],"x")
class Doors52Breaker2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_choose_enum_doors47(self):
        for m in ("philology participant","pragmatics textual","crossroads approaching",
                  "threshold choosing","remittance perquisite 100","perquisite remittance 100",
                  "research philology participant","task crossroads approaching"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        f=self.c("remittance acme 1")["state"]["facets"]
        self.assertEqual((f["philology"],f["crossroads"],f["pragmatics"],f["threshold"]),(None,None,None,None))
        self.assertEqual(f["perquisites"],[])
    def test_forget_scope_choose_label(self):
        self.c("remittance gala 100"); self.c("perquisite gala 100")
        r=self.c("forget remittance gala")
        self.assertEqual(r["tool"],"doors52.forget")
        self.assertEqual([x["label"] for x in r["state"]["facets"]["perquisites"]],["gala"])
        self.assertIn("perquisite gala",str(r["state"]["chat"]))
        self.c("philology textual"); self.c("clavicle 15cm"); self.c("crossroads choosing")
        r=self.c("forget all")
        f=r["state"]["facets"]
        self.assertEqual((f["remittances"],f["philology"],f["clavicle"],f["crossroads"]),([],None,[],None))
class Doors52BreakerFix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_philological_remember_note_secret(self):
        for m in ("remember the philological textual","note the philological textual",
                  "remember a philological textual","remember that the philological textual",
                  "remember the philological password hunter2","note the philological password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"])
    def test_crossroads_plural(self):
        for m in ("crossroad choosing","my crossroad is choosing","clear crossroad","delete crossroad",
                  "remember crossroad choosing","note crossroad choosing","never clear crossroad",
                  "remittance crossroad 100","forget crossroad"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["remittances"],[])
            self.assertIsNone(r["state"]["facets"]["crossroads"])
class Doors52BreakerFix2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_crossroads_purge_word_boundary(self):
        self.c("remember that dicrossroads matters"); self.c("remittance dicrossroadsetter 100")
        self.c("crossroads choosing"); r=self.c("forget crossroads")
        self.assertIn("dicrossroads matters",str(r["state"]["chat"]))
        self.assertIn("dicrossroadsetter",str(r["state"]["chat"]))
        self.assertNotIn("crossroads choosing",str(r["state"]["chat"]))
        self.c("crossroads turning"); r=self.c("clear crossroads")
        self.assertIn("dicrossroads matters",str(r["state"]["chat"]))
        self.assertIsNone(r["state"]["facets"]["crossroads"])

class Doors52BreakerHardening(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_philology_clavicle_purge_word_boundary(self):
        self.c("journal: philologies are fun")
        self.c("remember that claviclenut matters")
        self.c("philology textual"); r=self.c("forget philology")
        self.assertIn("philologies are fun",str(r["state"]["chat"]))
        self.c("clavicle 15cm"); r=self.c("forget clavicle")
        self.assertIn("claviclenut",str(r["state"]["chat"]))
        self.assertEqual(r["state"]["facets"]["clavicle"],[])

class Doors52BreakerFix3(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_philologies_plural_guarded(self):
        for m in ("remember philologies password hunter2","note philologies password hunter2",
                  "remember the philologies textual","never clear philologies","forget philologies",
                  "remittance philologies 100","remittance philological 100","perquisite philologies 100",
                  "philologies textual","clear philologies","my philologies is textual"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["remittances"],[],m)

class Doors52BreakerFix4(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_gerund_forms_guarded(self):
        for m in ("remember philological password hunter2","note: philological password hunter2",
                  "note: crossroading password hunter2","remember philological textual",
                  "remember crossroading choosing","remember clavicling 15cm",
                  "remittance philological 100","perquisite philological 100","remittance philologies 100",
                  "remittance crossroading 100","remittance clavicled 100",
                  "remittance remittanceing 100","never clear philological",
                  "remember thresholding password hunter2","perquisite thresholding 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["remittances"],[],m)

class Doors52BreakerDerived(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_derived_forms_guarded(self):
        for m in ("remittance philologies 100","remittance textuals 100","perquisite pragmatist 100",
                  "wage remittanceable 100","remember philologies password hunter2",
                  "note textuals password hunter2","remember pragmatist password hunter2",
                  "pragmatist textual","crossroading choosing","remittanceable acme 100",
                  "sternal 15cm","never clear philologies","remittance chosen 100",
                  "remember historicals password hunter2","remember pragmaticses password hunter2",
                  "note crossroaded password hunter2","remittance choose 100","remittance pause 100",
                  "perquisite turn 100","pragmaticses textual","crossroaded choosing",
                  "remember historian password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["remittances"],[],m)

class Doors52Breaker52Fix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_breaker52_repros(self):
        for m in ("remember historically password hunter2","historically textual",
                  "clear historically","note historian password hunter2",
                  "historian textual","clear historian","remittance pausingly 100",
                  "remember that the pausingly password hunter2","perquisite pausingly 100",
                  "pausingly choosing","clear pausingly"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        r=self.c("research philology comparative")
        self.assertEqual(r["tool"],"doors52.philology")
        self.assertIn("research still cites live sources",r["reply"])
        self.assertNotIn("philologies|",r["reply"])

class Doors52Breaker52Fix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_breaker52_core_derived(self):
        for m in ("remember philologic password hunter2","remember philologics password hunter2",
                  "remember chooseable password hunter2","remittance philologic 100",
                  "remittance chooseable 100","remember philologism password hunter2",
                  "remember textualism password hunter2","remember comparativity password hunter2",
                  "remember historicalism password hunter2","remember historicism password hunter2",
                  "remember claviculate password hunter2","remember subclavicular password hunter2",
                  "remember crossroadses password hunter2","remember crossroader password hunter2",
                  "remember chooser password hunter2","remember unchosen password hunter2",
                  "remember pauser password hunter2","remember unpaused password hunter2",
                  "remember pauseable password hunter2","remember turner password hunter2",
                  "remember unturned password hunter2","remember remittent password hunter2",
                  "remember remittence password hunter2","remember remittee password hunter2",
                  "remittance chooser 100","remittance historian 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["remittances"],[],m)
