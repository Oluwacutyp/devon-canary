import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors51(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_perquisite_lifecycle(self):
        r=self.c("perquisite acme 4000"); self.assertEqual(r["tool"],"doors51.perquisite")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received perquisite acme 1500")["reply"])
        self.assertEqual(self.c("received perquisite acme 3000")["tool"],"doors51.refused-over")
        self.assertIn("Fully in",self.c("received perquisite acme 2500")["reply"])
        self.assertEqual(self.c("perquisite acme 1")["tool"],"doors51.perquisite-dupe")
        self.assertEqual(r["state"]["facets"]["perquisite_expected_total"],4000)
    def test_reserved_secret_cross(self):
        for m in ("perquisite cashback 100","cashback perquisite 100","perquisite pragmatics 100",
                  "perquisite password-hunter2 100","perquisite ghp-abcdefghij 100","perquisite thresholds 100",
                  "perquisite sternum 100","perquisite crossing 100","perquisite deictic 100","perquisite ethnography 100",
                  "perquisite pelvis 100","perquisite waypoint 100","allowance perquisite 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["perquisites"],[])
    def test_never_confirm_own(self):
        self.c("perquisite acme 100"); self.c("cashback acme 100")
        self.c("never received perquisite"); self.c("never received cashback")
        self.assertEqual(self.c("received perquisite acme 100")["tool"],"doors51.refused-rule")
        self.c("confirm received cashback acme 100")
        self.assertEqual(self.c("received perquisite acme 100")["tool"],"doors51.refused-rule")
        self.assertIn("Fully in",self.c("confirm received perquisite acme 100")["reply"])
    def test_pragmatics_threshold_guards(self):
        r=self.c("research pragmatics implicature")
        self.assertEqual(r["state"]["facets"]["pragmatics"],"implicature")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear pragmatics"); self.c("task threshold returning"); self.c("never clear threshold")
        self.assertIn("refused",self.c("clear pragmatics")["tool"])
        self.assertIn("refused",self.c("forget threshold")["tool"])
        self.assertEqual(self.c("pragmatics deictic")["tool"],"doors51.refused-rule")
        self.c("confirm clear threshold")
        self.assertIsNone(self.c("confirm clear pragmatics")["state"]["facets"]["pragmatics"])
    def test_sternum(self):
        r=self.c("please sternum 18.5cm please"); self.assertEqual(r["tool"],"doors51.sternum")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("sternum 5cm")["tool"],"doors51.refused-range")
        self.assertEqual(self.c("sternum 18.123cm")["tool"],"doors51.refused-range")
        self.assertEqual(self.c("forget sternum")["state"]["facets"]["sternum"],[])
        self.assertEqual(self.c("forget sternum")["tool"],"doors51.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("perquisite ad 100"); self.c("perquisite advisory-gala 200")
        self.c("received perquisite advisory-gala 200")
        r=self.c("forget perquisite ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received perquisite advisory-gala")
        self.assertEqual(r["tool"],"doors51.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("perquisites acme 100","pragmatic deictic","forget sternums",
                  "my threshold is crossing","delete perquisite acme","perquisite acme",
                  "confirm clear perquisite","never clear sternum","threshold final",
                  "add perquisite acme 100","track sternum 18cm","set threshold crossing"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("perquisite acme - 100")["tool"],"doors51.refused-amount")
        self.assertEqual(self.c("perquisite acme -100")["tool"],"doors51.refused-compound")
        for i in range(50): self.c(f"perquisite cap{i} 100")
        self.assertEqual(self.c("perquisite onemore 100")["tool"],"doors51.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"perquisites":123,"sternum":123,"rules":123,
            "pragmatics":"bogus","threshold":"final"}
        f=app._facets(me); self.assertEqual((f["perquisites"],f["sternum"],f["pragmatics"],f["threshold"]),([],[],None,None))
        me["facets"]={"perquisites":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "sternum":[{"cm":18.123},{"cm":18.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["perquisites"]],["ok2"])
        self.assertEqual(f["perquisites"][0]["received"],100)
        self.assertEqual(len(f["sternum"]),1); self.assertEqual(f["sternum"][0]["t"],"")
    def test_forget_everything(self):
        self.c("perquisite acme 100"); self.c("pragmatics deictic")
        self.c("sternum 18cm"); self.c("threshold crossing")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["perquisites"],f["pragmatics"],f["sternum"],f["threshold"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors51Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_turn_redacted(self):
        self.c("perquisite advisory-gala 200"); self.c("received perquisite advisory-gala 200")
        r=self.c("forget received perquisite advisory-gala")
        self.assertEqual(r["tool"],"doors51.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("threshold crossing"); r=self.c("forget threshold")
        self.assertNotIn("forget threshold",str(r["state"]["chats"]))
    def test_cross_secret_compound(self):
        for m in ("perquisite pragmatics 100","cashback perquisite 100","perquisite crossing 100",
                  "remember pragmatics deictic","note: threshold crossing",
                  "remember perquisite password hunter2","forget sternums",
                  "clear thresholds","never clear sternum","delete threshold",
                  "my threshold is crossing","research pragmatic deictic",
                  "add perquisite acme 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        self.assertEqual(self.c("perquisite x 1")["state"]["facets"]["perquisites"][0]["label"],"x")
class Doors51Breaker2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cross_enum_doors47(self):
        for m in ("pragmatics participant","ethnography deictic","threshold approaching",
                  "waypoint crossing","perquisite cashback 100","cashback perquisite 100",
                  "research pragmatics participant","task threshold approaching"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        f=self.c("perquisite acme 1")["state"]["facets"]
        self.assertEqual((f["pragmatics"],f["threshold"],f["ethnography"],f["waypoint"]),(None,None,None,None))
        self.assertEqual(f["cashbacks"],[])
    def test_forget_scope_cross_label(self):
        self.c("perquisite gala 100"); self.c("cashback gala 100")
        r=self.c("forget perquisite gala")
        self.assertEqual(r["tool"],"doors51.forget")
        self.assertEqual([x["label"] for x in r["state"]["facets"]["cashbacks"]],["gala"])
        self.assertIn("cashback gala",str(r["state"]["chat"]))
        self.c("pragmatics deictic"); self.c("sternum 18cm"); self.c("threshold crossing")
        r=self.c("forget all")
        f=r["state"]["facets"]
        self.assertEqual((f["perquisites"],f["pragmatics"],f["sternum"],f["threshold"]),([],None,[],None))
class Doors51BreakerFix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_pragmatic_remember_note_secret(self):
        for m in ("remember the pragmatic deictic","note the pragmatic deictic",
                  "remember a pragmatic deictic","remember that the pragmatic deictic",
                  "remember the pragmatic password hunter2","note the pragmatic password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"])
    def test_thresholds_plural(self):
        for m in ("thresholds crossing","my thresholds is crossing","clear thresholds","delete thresholds",
                  "remember thresholds crossing","note thresholds crossing","never clear thresholds",
                  "perquisite thresholds 100","forget thresholds"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["perquisites"],[])
            self.assertIsNone(r["state"]["facets"]["threshold"])
class Doors51BreakerFix2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_threshold_purge_word_boundary(self):
        self.c("remember that dithreshold matters"); self.c("perquisite dithresholdsetter 100")
        self.c("threshold crossing"); r=self.c("forget threshold")
        self.assertIn("dithreshold matters",str(r["state"]["chat"]))
        self.assertIn("dithresholdsetter",str(r["state"]["chat"]))
        self.assertNotIn("threshold crossing",str(r["state"]["chat"]))
        self.c("threshold returning"); r=self.c("clear threshold")
        self.assertIn("dithreshold matters",str(r["state"]["chat"]))
        self.assertIsNone(r["state"]["facets"]["threshold"])

class Doors51BreakerHardening(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_pragmatics_sternum_purge_word_boundary(self):
        self.c("journal: pragmaticses are fun")
        self.c("remember that sternumnut matters")
        self.c("pragmatics deictic"); r=self.c("forget pragmatics")
        self.assertIn("pragmaticses are fun",str(r["state"]["chat"]))
        self.c("sternum 18cm"); r=self.c("forget sternum")
        self.assertIn("sternumnut",str(r["state"]["chat"]))
        self.assertEqual(r["state"]["facets"]["sternum"],[])

class Doors51BreakerFix3(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_pragmaticses_plural_guarded(self):
        for m in ("remember pragmaticses password hunter2","note pragmaticses password hunter2",
                  "remember the pragmaticses deictic","never clear pragmaticses","forget pragmaticses",
                  "perquisite pragmaticses 100","perquisite pragmatic 100","cashback pragmaticses 100",
                  "pragmaticses deictic","clear pragmaticses","my pragmaticses is deictic"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["perquisites"],[],m)

class Doors51BreakerFix4(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_gerund_forms_guarded(self):
        for m in ("remember pragmatic password hunter2","note: pragmatic password hunter2",
                  "note: thresholding password hunter2","remember pragmatic deictic",
                  "remember thresholding crossing","remember sternuming 18cm",
                  "perquisite pragmatic 100","cashback pragmatic 100","perquisite pragmaticses 100",
                  "perquisite thresholding 100","perquisite sternumed 100",
                  "perquisite perquisiteing 100","never clear pragmatic",
                  "remember stancing password hunter2","cashback stancing 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["perquisites"],[],m)

class Doors51BreakerDerived(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_derived_forms_guarded(self):
        for m in ("perquisite pragmaticses 100","perquisite deictics 100","cashback ethnographer 100",
                  "wage perquisiteable 100","remember pragmaticses password hunter2",
                  "note deictics password hunter2","remember ethnographer password hunter2",
                  "ethnographer deictic","thresholding crossing","perquisiteable acme 100",
                  "pelvic 18cm","never clear pragmaticses","perquisite crossed 100",
                  "remember presuppositions password hunter2","remember ethnographist password hunter2",
                  "note thresholded password hunter2","perquisite cross 100","perquisite hold 100",
                  "cashback return 100","ethnographist deictic","thresholded crossing",
                  "remember autoethnographer password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["perquisites"],[],m)

class Doors51Breaker51Fix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_breaker51_repros(self):
        for m in ("remember presuppositionally password hunter2","presuppositionally deictic",
                  "clear presuppositionally","note presupposer password hunter2",
                  "presupposer deictic","clear presupposer","perquisite holdingly 100",
                  "remember that the holdingly password hunter2","cashback holdingly 100",
                  "holdingly crossing","clear holdingly"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        r=self.c("research pragmatics implicature")
        self.assertEqual(r["tool"],"doors51.pragmatics")
        self.assertIn("research still cites live sources",r["reply"])
        self.assertNotIn("pragmaticses|",r["reply"])
