import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors54(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_bounty_lifecycle(self):
        r=self.c("bounty acme 4000"); self.assertEqual(r["tool"],"doors54.bounty")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received bounty acme 1500")["reply"])
        self.assertEqual(self.c("received bounty acme 3000")["tool"],"doors54.refused-over")
        self.assertIn("Fully in",self.c("received bounty acme 2500")["reply"])
        self.assertEqual(self.c("bounty acme 1")["tool"],"doors54.bounty-dupe")
        self.assertEqual(r["state"]["facets"]["bounty_expected_total"],4000)
    def test_reserved_secret_journey(self):
        for m in ("bounty escrow 100","escrow bounty 100","bounty cartography 100",
                  "bounty password-hunter2 100","bounty ghp-abcdefghij 100","bounty odyssey 100",
                  "bounty humerus 100","bounty roaming 100","bounty topographic 100","bounty lexicography 100",
                  "bounty scapula 100","bounty pilgrimage 100","allowance bounty 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["bounties"],[])
    def test_never_confirm_own(self):
        self.c("bounty acme 100"); self.c("escrow acme 100")
        self.c("never received bounty"); self.c("never received escrow")
        self.assertEqual(self.c("received bounty acme 100")["tool"],"doors54.refused-rule")
        self.c("confirm received escrow acme 100")
        self.assertEqual(self.c("received bounty acme 100")["tool"],"doors54.refused-rule")
        self.assertIn("Fully in",self.c("confirm received bounty acme 100")["reply"])
    def test_cartography_odyssey_guards(self):
        r=self.c("research cartography chorographic")
        self.assertEqual(r["state"]["facets"]["cartography"],"chorographic")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear cartography"); self.c("task odyssey homecoming"); self.c("never clear odyssey")
        self.assertIn("refused",self.c("clear cartography")["tool"])
        self.assertIn("refused",self.c("forget odyssey")["tool"])
        self.assertEqual(self.c("cartography topographic")["tool"],"doors54.refused-rule")
        self.c("confirm clear odyssey")
        self.assertIsNone(self.c("confirm clear cartography")["state"]["facets"]["cartography"])
    def test_humerus(self):
        r=self.c("please humerus 30.5cm please"); self.assertEqual(r["tool"],"doors54.humerus")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("humerus 20cm")["tool"],"doors54.refused-range")
        self.assertEqual(self.c("humerus 30.123cm")["tool"],"doors54.refused-range")
        self.assertEqual(self.c("forget humerus")["state"]["facets"]["humerus"],[])
        self.assertEqual(self.c("forget humerus")["tool"],"doors54.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("bounty ad 100"); self.c("bounty advisory-gala 200")
        self.c("received bounty advisory-gala 200")
        r=self.c("forget bounty ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received bounty advisory-gala")
        self.assertEqual(r["tool"],"doors54.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("bounties acme 100","cartographical topographic","forget humeri",
                  "my odyssey is roaming","delete bounty acme","bounty acme",
                  "confirm clear bounty","never clear humerus","odyssey final",
                  "add bounty acme 100","track humerus 30cm","set odyssey roaming"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("bounty acme - 100")["tool"],"doors54.refused-amount")
        self.assertEqual(self.c("bounty acme -100")["tool"],"doors54.refused-compound")
        for i in range(50): self.c(f"bounty cap{i} 100")
        self.assertEqual(self.c("bounty onemore 100")["tool"],"doors54.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"bounties":123,"humerus":123,"rules":123,
            "cartography":"bogus","odyssey":"final"}
        f=app._facets(me); self.assertEqual((f["bounties"],f["humerus"],f["cartography"],f["odyssey"]),([],[],None,None))
        me["facets"]={"bounties":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "humerus":[{"cm":30.123},{"cm":30.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["bounties"]],["ok2"])
        self.assertEqual(f["bounties"][0]["received"],100)
        self.assertEqual(len(f["humerus"]),1); self.assertEqual(f["humerus"][0]["t"],"")
    def test_forget_everything(self):
        self.c("bounty acme 100"); self.c("cartography topographic")
        self.c("humerus 30cm"); self.c("odyssey roaming")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["bounties"],f["cartography"],f["humerus"],f["odyssey"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors54Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_turn_redacted(self):
        self.c("bounty advisory-gala 200"); self.c("received bounty advisory-gala 200")
        r=self.c("forget received bounty advisory-gala")
        self.assertEqual(r["tool"],"doors54.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("odyssey roaming"); r=self.c("forget odyssey")
        self.assertNotIn("forget odyssey",str(r["state"]["chats"]))
    def test_journey_secret_compound(self):
        for m in ("bounty cartography 100","escrow bounty 100","bounty roaming 100",
                  "remember cartography topographic","note: odyssey roaming",
                  "remember bounty password hunter2","forget humeri",
                  "clear odysseus","never clear humerus","delete odyssey",
                  "my odyssey is roaming","research cartographical topographic",
                  "add bounty acme 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        self.assertEqual(self.c("bounty x 1")["state"]["facets"]["bounties"][0]["label"],"x")
class Doors54Breaker2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_journey_enum_doors47(self):
        for m in ("cartography participant","lexicography topographic","odyssey approaching",
                  "pilgrimage roaming","bounty escrow 100","escrow bounty 100",
                  "research cartography participant","task odyssey approaching"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        f=self.c("bounty acme 1")["state"]["facets"]
        self.assertEqual((f["cartography"],f["odyssey"],f["lexicography"],f["pilgrimage"]),(None,None,None,None))
        self.assertEqual(f["escrows"],[])
    def test_forget_scope_journey_label(self):
        self.c("bounty gala 100"); self.c("escrow gala 100")
        r=self.c("forget bounty gala")
        self.assertEqual(r["tool"],"doors54.forget")
        self.assertEqual([x["label"] for x in r["state"]["facets"]["escrows"]],["gala"])
        self.assertIn("escrow gala",str(r["state"]["chat"]))
        self.c("cartography topographic"); self.c("humerus 30cm"); self.c("odyssey roaming")
        r=self.c("forget all")
        f=r["state"]["facets"]
        self.assertEqual((f["bounties"],f["cartography"],f["humerus"],f["odyssey"]),([],None,[],None))
class Doors54BreakerFix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cartographical_remember_note_secret(self):
        for m in ("remember the cartographical topographic","note the cartographical topographic",
                  "remember a cartographical topographic","remember that the cartographical topographic",
                  "remember the cartographical password hunter2","note the cartographical password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"])
    def test_odyssey_plural(self):
        for m in ("odysseus roaming","my odysseus is roaming","clear odysseus","delete odysseus",
                  "remember odysseus roaming","note odysseus roaming","never clear odysseus",
                  "bounty odysseus 100","forget odysseus"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["bounties"],[])
            self.assertIsNone(r["state"]["facets"]["odyssey"])
class Doors54BreakerFix2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_odyssey_purge_word_boundary(self):
        self.c("remember that diodyssey matters"); self.c("bounty diodysseyetter 100")
        self.c("odyssey roaming"); r=self.c("forget odyssey")
        self.assertIn("diodyssey matters",str(r["state"]["chat"]))
        self.assertIn("diodysseyetter",str(r["state"]["chat"]))
        self.assertNotIn("odyssey roaming",str(r["state"]["chat"]))
        self.c("odyssey homecoming"); r=self.c("clear odyssey")
        self.assertIn("diodyssey matters",str(r["state"]["chat"]))
        self.assertIsNone(r["state"]["facets"]["odyssey"])

class Doors54BreakerHardening(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cartography_humerus_purge_word_boundary(self):
        self.c("journal: cartographies are fun")
        self.c("remember that humerusnut matters")
        self.c("cartography topographic"); r=self.c("forget cartography")
        self.assertIn("cartographies are fun",str(r["state"]["chat"]))
        self.c("humerus 30cm"); r=self.c("forget humerus")
        self.assertIn("humerusnut",str(r["state"]["chat"]))
        self.assertEqual(r["state"]["facets"]["humerus"],[])

class Doors54BreakerFix3(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cartographies_plural_guarded(self):
        for m in ("remember cartographies password hunter2","note cartographies password hunter2",
                  "remember the cartographies topographic","never clear cartographies","forget cartographies",
                  "bounty cartographies 100","bounty cartographical 100","escrow cartographies 100",
                  "cartographies topographic","clear cartographies","my cartographies is topographic"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["bounties"],[],m)

class Doors54BreakerFix4(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_gerund_forms_guarded(self):
        for m in ("remember cartographical password hunter2","note: cartographical password hunter2",
                  "note: odysseusaging password hunter2","remember cartographical topographic",
                  "remember odysseusaging roaming","remember humerusing 30cm",
                  "bounty cartographical 100","escrow cartographical 100","bounty cartographies 100",
                  "bounty odysseusaging 100","bounty humerid 100",
                  "bounty bountying 100","never clear cartographical",
                  "remember pilgrimageing password hunter2","escrow pilgrimageing 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["bounties"],[],m)

class Doors54BreakerDerived(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_derived_forms_guarded(self):
        for m in ("bounty cartographies 100","bounty topographics 100","escrow pragmatist 100",
                  "wage bountyable 100","remember cartographies password hunter2",
                  "note topographics password hunter2","remember pragmatist password hunter2",
                  "pragmatist topographic","odysseusaging roaming","bountyable acme 100",
                  "sternal 30cm","never clear cartographies","bounty chosen 100",
                  "remember thematics password hunter2","remember lexicographyes password hunter2",
                  "note odysseused password hunter2","bounty journey 100","bounty pause 100",
                  "escrow turn 100","lexicographyes topographic","odysseused roaming",
                  "remember historian password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["bounties"],[],m)

class Doors54Breaker52Fix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_breaker53_repros(self):
        for m in ("remember thematicly password hunter2","thematicly topographic",
                  "clear thematicly","note historian password hunter2",
                  "historian topographic","clear historian","bounty questingly 100",
                  "remember that the questingly password hunter2","escrow questingly 100",
                  "questingly roaming","clear questingly"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        r=self.c("research cartography chorographic")
        self.assertEqual(r["tool"],"doors54.cartography")
        self.assertIn("research still cites live sources",r["reply"])
        self.assertNotIn("cartographies|",r["reply"])

class Doors54Breaker52Fix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_breaker53_core_derived(self):
        for m in ("remember lexicographic password hunter2","remember lexicographics password hunter2",
                  "remember journeyable password hunter2","bounty lexicographic 100",
                  "bounty journeyable 100","remember philologism password hunter2",
                  "remember topographicism password hunter2","remember comparativity password hunter2",
                  "remember thematicism password hunter2","remember historicism password hunter2",
                  "remember claviculate password hunter2","remember subclavicular password hunter2",
                  "remember odysseyes password hunter2","remember odysseuser password hunter2",
                  "remember journeyr password hunter2","remember unchosen password hunter2",
                  "remember pauser password hunter2","remember unpaused password hunter2",
                  "remember pauseable password hunter2","remember turner password hunter2",
                  "remember unturned password hunter2","remember remittent password hunter2",
                  "remember remittence password hunter2","remember remittee password hunter2",
                  "bounty journeyr 100","bounty historian 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["bounties"],[],m)

class Doors54Cross52(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cross52_canonical_and_guards(self):
        # previous generation canonical forms still work (fall through)
        self.assertEqual(self.c("escrow gala 100")["tool"],"doors53.escrow")
        self.assertEqual(self.c("research lexicography diachronic")["state"]["facets"]["lexicography"],"diachronic")
        self.assertEqual(self.c("scapula 15cm")["tool"],"doors53.scapula")
        self.assertEqual(self.c("task pilgrimage arriving")["state"]["facets"]["pilgrimage"],"arriving")
        # cross labels both directions refused
        for m in ("bounty escrow 100","escrow bounty 100","bounty lexicography 100",
                  "escrow cartography 100","bounty pilgrimage 100","escrow odyssey 100",
                  "bounty scapula 100","escrow humerus 100","bounty synchronic 100",
                  "escrow topographic 100","bounty journeying 100","escrow roaming 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        # word-boundary purge: superstring turns survive
        self.c("journal: diodyssey cartographies humerusnut notes")
        self.c("cartography topographic"); self.c("humerus 30cm"); self.c("odyssey roaming")
        self.c("forget cartography"); self.c("forget humerus"); self.c("forget odyssey")
        self.assertIn("diodyssey",str(self.c("bounty acme 1")["state"]["chat"]))

class Doors54Breaker53Fix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_breaker53_derived(self):
        for w in ("chorographicly","lexicographist","lexicographists","odysseusing","rearrive",
                  "topographicly","synchronness","chorographicness","diachronists","rehomecoming",
                  "rejourney","topographicness","synchronists","unarrived","unbountying",
                  "unthematic","unjourneyed"):
            for m in (f"remember {w} password hunter2", f"bounty {w} 100", f"escrow {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["bounties"],[],m)

class Doors54Breaker54Fix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_breaker54_derived(self):
        for w in ("bountys","bountyed","bountyer","bountyment","bountyage","bountyee",
                  "bountiing","bountilike","nonbounti","unbountyed","thematical","themater",
                  "thematy","topographness","humeruss","humeris","humerate","humeraly",
                  "odysse","odysseing","odysseed","odysseuslike","odysseuss","odysseanlike",
                  "homecomable","homecomal","thematicity","cartographys","bountiage",
                  "unhomecomed","bountyence","interthematic"):
            for m in (f"remember {w} password hunter2", f"bounty {w} 100", f"escrow {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["bounties"],[],m)
