import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors50(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cashback_lifecycle(self):
        r=self.c("cashback acme 4000"); self.assertEqual(r["tool"],"doors50.cashback")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received cashback acme 1500")["reply"])
        self.assertEqual(self.c("received cashback acme 3000")["tool"],"doors50.refused-over")
        self.assertIn("Fully in",self.c("received cashback acme 2500")["reply"])
        self.assertEqual(self.c("cashback acme 1")["tool"],"doors50.cashback-dupe")
        self.assertEqual(r["state"]["facets"]["cashback_expected_total"],4000)
    def test_reserved_secret_cross(self):
        for m in ("cashback refund 100","refund cashback 100","cashback ethnography 100",
                  "cashback password-hunter2 100","cashback ghp-abcdefghij 100","cashback waypoints 100",
                  "cashback pelvis 100","cashback approaching 100","cashback participant 100","cashback taxonomy 100",
                  "cashback ribcage 100","cashback compass 100","allowance cashback 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["cashbacks"],[])
    def test_never_confirm_own(self):
        self.c("cashback acme 100"); self.c("refund acme 100")
        self.c("never received cashback"); self.c("never received refund")
        self.assertEqual(self.c("received cashback acme 100")["tool"],"doors50.refused-rule")
        self.c("confirm received refund acme 100")
        self.assertEqual(self.c("received cashback acme 100")["tool"],"doors50.refused-rule")
        self.assertIn("Fully in",self.c("confirm received cashback acme 100")["reply"])
    def test_ethnography_waypoint_guards(self):
        r=self.c("research ethnography observational")
        self.assertEqual(r["state"]["facets"]["ethnography"],"observational")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear ethnography"); self.c("task waypoint departing"); self.c("never clear waypoint")
        self.assertIn("refused",self.c("clear ethnography")["tool"])
        self.assertIn("refused",self.c("forget waypoint")["tool"])
        self.assertEqual(self.c("ethnography participant")["tool"],"doors50.refused-rule")
        self.c("confirm clear waypoint")
        self.assertIsNone(self.c("confirm clear ethnography")["state"]["facets"]["ethnography"])
    def test_pelvis(self):
        r=self.c("please pelvis 98.5cm please"); self.assertEqual(r["tool"],"doors50.pelvis")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("pelvis 5cm")["tool"],"doors50.refused-range")
        self.assertEqual(self.c("pelvis 98.123cm")["tool"],"doors50.refused-range")
        self.assertEqual(self.c("forget pelvis")["state"]["facets"]["pelvis"],[])
        self.assertEqual(self.c("forget pelvis")["tool"],"doors50.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("cashback ad 100"); self.c("cashback advisory-gala 200")
        self.c("received cashback advisory-gala 200")
        r=self.c("forget cashback ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received cashback advisory-gala")
        self.assertEqual(r["tool"],"doors50.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("cashbacks acme 100","ethnographic participant","forget pelvises",
                  "my waypoint is approaching","delete cashback acme","cashback acme",
                  "confirm clear cashback","never clear pelvis","waypoint final",
                  "add cashback acme 100","track pelvis 98cm","set waypoint approaching"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("cashback acme - 100")["tool"],"doors50.refused-amount")
        self.assertEqual(self.c("cashback acme -100")["tool"],"doors50.refused-compound")
        for i in range(50): self.c(f"cashback cap{i} 100")
        self.assertEqual(self.c("cashback onemore 100")["tool"],"doors50.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"cashbacks":123,"pelvis":123,"rules":123,
            "ethnography":"bogus","waypoint":"final"}
        f=app._facets(me); self.assertEqual((f["cashbacks"],f["pelvis"],f["ethnography"],f["waypoint"]),([],[],None,None))
        me["facets"]={"cashbacks":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "pelvis":[{"cm":92.123},{"cm":92.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["cashbacks"]],["ok2"])
        self.assertEqual(f["cashbacks"][0]["received"],100)
        self.assertEqual(len(f["pelvis"]),1); self.assertEqual(f["pelvis"][0]["t"],"")
    def test_forget_everything(self):
        self.c("cashback acme 100"); self.c("ethnography participant")
        self.c("pelvis 98cm"); self.c("waypoint approaching")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["cashbacks"],f["ethnography"],f["pelvis"],f["waypoint"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors50Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_turn_redacted(self):
        self.c("cashback advisory-gala 200"); self.c("received cashback advisory-gala 200")
        r=self.c("forget received cashback advisory-gala")
        self.assertEqual(r["tool"],"doors50.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("waypoint approaching"); r=self.c("forget waypoint")
        self.assertNotIn("forget waypoint",str(r["state"]["chats"]))
    def test_cross_secret_compound(self):
        for m in ("cashback ethnography 100","refund cashback 100","cashback approaching 100",
                  "remember ethnography participant","note: waypoint approaching",
                  "remember cashback password hunter2","forget pelvises",
                  "clear waypoints","never clear pelvis","delete waypoint",
                  "my waypoint is approaching","research ethnographic participant",
                  "add cashback acme 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        self.assertEqual(self.c("cashback x 1")["state"]["facets"]["cashbacks"][0]["label"],"x")
class Doors50Breaker2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cross_enum_doors47(self):
        for m in ("ethnography hierarchical","taxonomy participant","waypoint inward",
                  "compass approaching","cashback refund 100","refund cashback 100",
                  "research ethnography hierarchical","task waypoint inward"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        f=self.c("cashback acme 1")["state"]["facets"]
        self.assertEqual((f["ethnography"],f["waypoint"],f["taxonomy"],f["compass"]),(None,None,None,None))
        self.assertEqual(f["refunds"],[])
    def test_forget_scope_cross_label(self):
        self.c("cashback gala 100"); self.c("refund gala 100")
        r=self.c("forget cashback gala")
        self.assertEqual(r["tool"],"doors50.forget")
        self.assertEqual([x["label"] for x in r["state"]["facets"]["refunds"]],["gala"])
        self.assertIn("refund gala",str(r["state"]["chat"]))
        self.c("ethnography participant"); self.c("pelvis 98cm"); self.c("waypoint approaching")
        r=self.c("forget all")
        f=r["state"]["facets"]
        self.assertEqual((f["cashbacks"],f["ethnography"],f["pelvis"],f["waypoint"]),([],None,[],None))
class Doors50BreakerFix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_ethnographic_remember_note_secret(self):
        for m in ("remember the ethnographic participant","note the ethnographic participant",
                  "remember a ethnographic participant","remember that the ethnographic participant",
                  "remember the ethnographic password hunter2","note the ethnographic password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"])
    def test_waypoints_plural(self):
        for m in ("waypoints approaching","my waypoints is approaching","clear waypoints","delete waypoints",
                  "remember waypoints approaching","note waypoints approaching","never clear waypoints",
                  "cashback waypoints 100","forget waypoints"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["cashbacks"],[])
            self.assertIsNone(r["state"]["facets"]["waypoint"])
class Doors50BreakerFix2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_waypoint_purge_word_boundary(self):
        self.c("remember that diwaypoint matters"); self.c("cashback diwaypointsetter 100")
        self.c("waypoint approaching"); r=self.c("forget waypoint")
        self.assertIn("diwaypoint matters",str(r["state"]["chat"]))
        self.assertIn("diwaypointsetter",str(r["state"]["chat"]))
        self.assertNotIn("waypoint approaching",str(r["state"]["chat"]))
        self.c("waypoint departing"); r=self.c("clear waypoint")
        self.assertIn("diwaypoint matters",str(r["state"]["chat"]))
        self.assertIsNone(r["state"]["facets"]["waypoint"])

class Doors50BreakerHardening(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_ethnography_pelvis_purge_word_boundary(self):
        self.c("journal: ethnographies are fun")
        self.c("remember that pelvisnut matters")
        self.c("ethnography participant"); r=self.c("forget ethnography")
        self.assertIn("ethnographies are fun",str(r["state"]["chat"]))
        self.c("pelvis 98cm"); r=self.c("forget pelvis")
        self.assertIn("pelvisnut",str(r["state"]["chat"]))
        self.assertEqual(r["state"]["facets"]["pelvis"],[])

class Doors50BreakerFix3(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_ethnographies_plural_guarded(self):
        for m in ("remember ethnographies password hunter2","note ethnographies password hunter2",
                  "remember the ethnographies participant","never clear ethnographies","forget ethnographies",
                  "cashback ethnographies 100","cashback ethnographic 100","refund ethnographies 100",
                  "ethnographies participant","clear ethnographies","my ethnographies is participant"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["cashbacks"],[],m)

class Doors50BreakerFix4(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_gerund_forms_guarded(self):
        for m in ("remember ethnographic password hunter2","note: ethnographic password hunter2",
                  "note: waypointing password hunter2","remember ethnographic participant",
                  "remember waypointing approaching","remember pelvising 92cm",
                  "cashback ethnographic 100","refund ethnographic 100","cashback ethnographies 100",
                  "cashback waypointing 100","cashback pelvised 100",
                  "cashback cashbacking 100","never clear ethnographic",
                  "remember stancing password hunter2","refund stancing 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["cashbacks"],[],m)

class Doors50BreakerDerived(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_derived_forms_guarded(self):
        for m in ("cashback ethnographies 100","cashback participants 100","refund ethnographer 100",
                  "wage cashbackable 100","remember ethnographies password hunter2",
                  "note participants password hunter2","remember ethnographer password hunter2",
                  "ethnographer participant","waypointing approaching","cashbackable acme 100",
                  "pelvic 98cm","never clear ethnographies","cashback departed 100",
                  "remember autoethnography password hunter2","remember ethnographist password hunter2",
                  "note waypointed password hunter2","cashback approach 100","cashback rest 100",
                  "refund depart 100","ethnographist participant","waypointed approaching",
                  "remember autoethnographer password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["cashbacks"],[],m)
