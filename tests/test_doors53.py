import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors53(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_escrow_lifecycle(self):
        r=self.c("escrow acme 4000"); self.assertEqual(r["tool"],"doors53.escrow")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received escrow acme 1500")["reply"])
        self.assertEqual(self.c("received escrow acme 3000")["tool"],"doors53.refused-over")
        self.assertIn("Fully in",self.c("received escrow acme 2500")["reply"])
        self.assertEqual(self.c("escrow acme 1")["tool"],"doors53.escrow-dupe")
        self.assertEqual(r["state"]["facets"]["escrow_expected_total"],4000)
    def test_reserved_secret_journey(self):
        for m in ("escrow remittance 100","remittance escrow 100","escrow lexicography 100",
                  "escrow password-hunter2 100","escrow ghp-abcdefghij 100","escrow pilgrimage 100",
                  "escrow scapula 100","escrow journeying 100","escrow synchronic 100","escrow philology 100",
                  "escrow clavicle 100","escrow crossroads 100","allowance escrow 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["escrows"],[])
    def test_never_confirm_own(self):
        self.c("escrow acme 100"); self.c("remittance acme 100")
        self.c("never received escrow"); self.c("never received remittance")
        self.assertEqual(self.c("received escrow acme 100")["tool"],"doors53.refused-rule")
        self.c("confirm received remittance acme 100")
        self.assertEqual(self.c("received escrow acme 100")["tool"],"doors53.refused-rule")
        self.assertIn("Fully in",self.c("confirm received escrow acme 100")["reply"])
    def test_lexicography_pilgrimage_guards(self):
        r=self.c("research lexicography diachronic")
        self.assertEqual(r["state"]["facets"]["lexicography"],"diachronic")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear lexicography"); self.c("task pilgrimage arriving"); self.c("never clear pilgrimage")
        self.assertIn("refused",self.c("clear lexicography")["tool"])
        self.assertIn("refused",self.c("forget pilgrimage")["tool"])
        self.assertEqual(self.c("lexicography synchronic")["tool"],"doors53.refused-rule")
        self.c("confirm clear pilgrimage")
        self.assertIsNone(self.c("confirm clear lexicography")["state"]["facets"]["lexicography"])
    def test_scapula(self):
        r=self.c("please scapula 15.5cm please"); self.assertEqual(r["tool"],"doors53.scapula")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("scapula 5cm")["tool"],"doors53.refused-range")
        self.assertEqual(self.c("scapula 15.123cm")["tool"],"doors53.refused-range")
        self.assertEqual(self.c("forget scapula")["state"]["facets"]["scapula"],[])
        self.assertEqual(self.c("forget scapula")["tool"],"doors53.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("escrow ad 100"); self.c("escrow advisory-gala 200")
        self.c("received escrow advisory-gala 200")
        r=self.c("forget escrow ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received escrow advisory-gala")
        self.assertEqual(r["tool"],"doors53.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("escrows acme 100","lexicographical synchronic","forget scapulae",
                  "my pilgrimage is journeying","delete escrow acme","escrow acme",
                  "confirm clear escrow","never clear scapula","pilgrimage final",
                  "add escrow acme 100","track scapula 15cm","set pilgrimage journeying"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("escrow acme - 100")["tool"],"doors53.refused-amount")
        self.assertEqual(self.c("escrow acme -100")["tool"],"doors53.refused-compound")
        for i in range(50): self.c(f"escrow cap{i} 100")
        self.assertEqual(self.c("escrow onemore 100")["tool"],"doors53.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"escrows":123,"scapula":123,"rules":123,
            "lexicography":"bogus","pilgrimage":"final"}
        f=app._facets(me); self.assertEqual((f["escrows"],f["scapula"],f["lexicography"],f["pilgrimage"]),([],[],None,None))
        me["facets"]={"escrows":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "scapula":[{"cm":18.123},{"cm":18.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["escrows"]],["ok2"])
        self.assertEqual(f["escrows"][0]["received"],100)
        self.assertEqual(len(f["scapula"]),1); self.assertEqual(f["scapula"][0]["t"],"")
    def test_forget_everything(self):
        self.c("escrow acme 100"); self.c("lexicography synchronic")
        self.c("scapula 15cm"); self.c("pilgrimage journeying")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["escrows"],f["lexicography"],f["scapula"],f["pilgrimage"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors53Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_turn_redacted(self):
        self.c("escrow advisory-gala 200"); self.c("received escrow advisory-gala 200")
        r=self.c("forget received escrow advisory-gala")
        self.assertEqual(r["tool"],"doors53.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("pilgrimage journeying"); r=self.c("forget pilgrimage")
        self.assertNotIn("forget pilgrimage",str(r["state"]["chats"]))
    def test_journey_secret_compound(self):
        for m in ("escrow lexicography 100","remittance escrow 100","escrow journeying 100",
                  "remember lexicography synchronic","note: pilgrimage journeying",
                  "remember escrow password hunter2","forget scapulae",
                  "clear pilgrim","never clear scapula","delete pilgrimage",
                  "my pilgrimage is journeying","research lexicographical synchronic",
                  "add escrow acme 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        self.assertEqual(self.c("escrow x 1")["state"]["facets"]["escrows"][0]["label"],"x")
class Doors53Breaker2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_journey_enum_doors47(self):
        for m in ("lexicography participant","philology synchronic","pilgrimage approaching",
                  "crossroads journeying","escrow remittance 100","remittance escrow 100",
                  "research lexicography participant","task pilgrimage approaching"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        f=self.c("escrow acme 1")["state"]["facets"]
        self.assertEqual((f["lexicography"],f["pilgrimage"],f["philology"],f["crossroads"]),(None,None,None,None))
        self.assertEqual(f["remittances"],[])
    def test_forget_scope_journey_label(self):
        self.c("escrow gala 100"); self.c("remittance gala 100")
        r=self.c("forget escrow gala")
        self.assertEqual(r["tool"],"doors53.forget")
        self.assertEqual([x["label"] for x in r["state"]["facets"]["remittances"]],["gala"])
        self.assertIn("remittance gala",str(r["state"]["chat"]))
        self.c("lexicography synchronic"); self.c("scapula 15cm"); self.c("pilgrimage journeying")
        r=self.c("forget all")
        f=r["state"]["facets"]
        self.assertEqual((f["escrows"],f["lexicography"],f["scapula"],f["pilgrimage"]),([],None,[],None))
class Doors53BreakerFix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_lexicographical_remember_note_secret(self):
        for m in ("remember the lexicographical synchronic","note the lexicographical synchronic",
                  "remember a lexicographical synchronic","remember that the lexicographical synchronic",
                  "remember the lexicographical password hunter2","note the lexicographical password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"])
    def test_pilgrimage_plural(self):
        for m in ("pilgrim journeying","my pilgrim is journeying","clear pilgrim","delete pilgrim",
                  "remember pilgrim journeying","note pilgrim journeying","never clear pilgrim",
                  "escrow pilgrim 100","forget pilgrim"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["escrows"],[])
            self.assertIsNone(r["state"]["facets"]["pilgrimage"])
class Doors53BreakerFix2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_pilgrimage_purge_word_boundary(self):
        self.c("remember that dipilgrimage matters"); self.c("escrow dipilgrimageetter 100")
        self.c("pilgrimage journeying"); r=self.c("forget pilgrimage")
        self.assertIn("dipilgrimage matters",str(r["state"]["chat"]))
        self.assertIn("dipilgrimageetter",str(r["state"]["chat"]))
        self.assertNotIn("pilgrimage journeying",str(r["state"]["chat"]))
        self.c("pilgrimage arriving"); r=self.c("clear pilgrimage")
        self.assertIn("dipilgrimage matters",str(r["state"]["chat"]))
        self.assertIsNone(r["state"]["facets"]["pilgrimage"])

class Doors53BreakerHardening(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_lexicography_scapula_purge_word_boundary(self):
        self.c("journal: lexicographies are fun")
        self.c("remember that scapulanut matters")
        self.c("lexicography synchronic"); r=self.c("forget lexicography")
        self.assertIn("lexicographies are fun",str(r["state"]["chat"]))
        self.c("scapula 15cm"); r=self.c("forget scapula")
        self.assertIn("scapulanut",str(r["state"]["chat"]))
        self.assertEqual(r["state"]["facets"]["scapula"],[])

class Doors53BreakerFix3(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_lexicographies_plural_guarded(self):
        for m in ("remember lexicographies password hunter2","note lexicographies password hunter2",
                  "remember the lexicographies synchronic","never clear lexicographies","forget lexicographies",
                  "escrow lexicographies 100","escrow lexicographical 100","remittance lexicographies 100",
                  "lexicographies synchronic","clear lexicographies","my lexicographies is synchronic"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["escrows"],[],m)

class Doors53BreakerFix4(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_gerund_forms_guarded(self):
        for m in ("remember lexicographical password hunter2","note: lexicographical password hunter2",
                  "note: pilgrimaging password hunter2","remember lexicographical synchronic",
                  "remember pilgrimaging journeying","remember scapulaing 15cm",
                  "escrow lexicographical 100","remittance lexicographical 100","escrow lexicographies 100",
                  "escrow pilgrimaging 100","escrow scapulaed 100",
                  "escrow escrowing 100","never clear lexicographical",
                  "remember crossroadsing password hunter2","remittance crossroadsing 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["escrows"],[],m)

class Doors53BreakerDerived(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_derived_forms_guarded(self):
        for m in ("escrow lexicographies 100","escrow synchronics 100","remittance pragmatist 100",
                  "wage escrowable 100","remember lexicographies password hunter2",
                  "note synchronics password hunter2","remember pragmatist password hunter2",
                  "pragmatist synchronic","pilgrimaging journeying","escrowable acme 100",
                  "sternal 15cm","never clear lexicographies","escrow chosen 100",
                  "remember etymologicals password hunter2","remember philologyes password hunter2",
                  "note pilgrimed password hunter2","escrow journey 100","escrow pause 100",
                  "remittance turn 100","philologyes synchronic","pilgrimed journeying",
                  "remember historian password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["escrows"],[],m)

class Doors53Breaker52Fix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_breaker53_repros(self):
        for m in ("remember etymologically password hunter2","etymologically synchronic",
                  "clear etymologically","note historian password hunter2",
                  "historian synchronic","clear historian","escrow seekingly 100",
                  "remember that the seekingly password hunter2","remittance seekingly 100",
                  "seekingly journeying","clear seekingly"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        r=self.c("research lexicography diachronic")
        self.assertEqual(r["tool"],"doors53.lexicography")
        self.assertIn("research still cites live sources",r["reply"])
        self.assertNotIn("lexicographies|",r["reply"])

class Doors53Breaker52Fix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_breaker53_core_derived(self):
        for m in ("remember lexicographic password hunter2","remember lexicographics password hunter2",
                  "remember journeyable password hunter2","escrow lexicographic 100",
                  "escrow journeyable 100","remember philologism password hunter2",
                  "remember synchronicism password hunter2","remember comparativity password hunter2",
                  "remember etymologicalism password hunter2","remember historicism password hunter2",
                  "remember claviculate password hunter2","remember subclavicular password hunter2",
                  "remember pilgrimagees password hunter2","remember pilgrimer password hunter2",
                  "remember journeyr password hunter2","remember unchosen password hunter2",
                  "remember pauser password hunter2","remember unpaused password hunter2",
                  "remember pauseable password hunter2","remember turner password hunter2",
                  "remember unturned password hunter2","remember remittent password hunter2",
                  "remember remittence password hunter2","remember remittee password hunter2",
                  "escrow journeyr 100","escrow historian 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["escrows"],[],m)

class Doors53Cross52(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cross52_canonical_and_guards(self):
        # previous generation canonical forms still work (fall through)
        self.assertEqual(self.c("remittance gala 100")["tool"],"doors52.remittance")
        self.assertEqual(self.c("research philology comparative")["state"]["facets"]["philology"],"comparative")
        self.assertEqual(self.c("clavicle 15cm")["tool"],"doors52.clavicle")
        self.assertEqual(self.c("task crossroads turning")["state"]["facets"]["crossroads"],"turning")
        # cross labels both directions refused
        for m in ("escrow remittance 100","remittance escrow 100","escrow philology 100",
                  "remittance lexicography 100","escrow crossroads 100","remittance pilgrimage 100",
                  "escrow clavicle 100","remittance scapula 100","escrow textual 100",
                  "remittance synchronic 100","escrow choosing 100","remittance journeying 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        # word-boundary purge: superstring turns survive
        self.c("journal: dipilgrimage lexicographies scapulanut notes")
        self.c("lexicography synchronic"); self.c("scapula 15cm"); self.c("pilgrimage journeying")
        self.c("forget lexicography"); self.c("forget scapula"); self.c("forget pilgrimage")
        self.assertIn("dipilgrimage",str(self.c("escrow acme 1")["state"]["chat"]))

class Doors53Breaker53Fix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_breaker53_derived(self):
        for w in ("diachronicly","lexicographist","lexicographists","pilgriming","rearrive",
                  "synchronicly","synchronness","diachronicness","diachronists","rearriving",
                  "rejourney","synchronicness","synchronists","unarrived","unescrowing",
                  "unetymological","unjourneyed"):
            for m in (f"remember {w} password hunter2", f"escrow {w} 100", f"remittance {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["escrows"],[],m)
