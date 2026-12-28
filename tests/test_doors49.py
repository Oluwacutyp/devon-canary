import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors49(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_refund_lifecycle(self):
        r=self.c("refund acme 4000"); self.assertEqual(r["tool"],"doors49.refund")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received refund acme 1500")["reply"])
        self.assertEqual(self.c("received refund acme 3000")["tool"],"doors49.refused-over")
        self.assertIn("Fully in",self.c("received refund acme 2500")["reply"])
        self.assertEqual(self.c("refund acme 1")["tool"],"doors49.refund-dupe")
        self.assertEqual(r["state"]["facets"]["refund_expected_total"],4000)
    def test_reserved_secret_cross(self):
        for m in ("refund severance 100","severance refund 100","refund taxonomy 100",
                  "refund password-hunter2 100","refund ghp-abcdefghij 100","refund compasses 100",
                  "refund ribcage 100","refund inward 100","refund hierarchical 100","refund citation 100",
                  "refund chest 100","refund stance 100","allowance refund 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["refunds"],[])
    def test_never_confirm_own(self):
        self.c("refund acme 100"); self.c("severance acme 100")
        self.c("never received refund"); self.c("never received severance")
        self.assertEqual(self.c("received refund acme 100")["tool"],"doors49.refused-rule")
        self.c("confirm received severance acme 100")
        self.assertEqual(self.c("received refund acme 100")["tool"],"doors49.refused-rule")
        self.assertIn("Fully in",self.c("confirm received refund acme 100")["reply"])
    def test_taxonomy_compass_guards(self):
        r=self.c("research taxonomy faceted")
        self.assertEqual(r["state"]["facets"]["taxonomy"],"faceted")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear taxonomy"); self.c("task compass onward"); self.c("never clear compass")
        self.assertIn("refused",self.c("clear taxonomy")["tool"])
        self.assertIn("refused",self.c("forget compass")["tool"])
        self.assertEqual(self.c("taxonomy hierarchical")["tool"],"doors49.refused-rule")
        self.c("confirm clear compass")
        self.assertIsNone(self.c("confirm clear taxonomy")["state"]["facets"]["taxonomy"])
    def test_ribcage(self):
        r=self.c("please ribcage 92.5cm please"); self.assertEqual(r["tool"],"doors49.ribcage")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("ribcage 5cm")["tool"],"doors49.refused-range")
        self.assertEqual(self.c("ribcage 92.123cm")["tool"],"doors49.refused-range")
        self.assertEqual(self.c("forget ribcage")["state"]["facets"]["ribcage"],[])
        self.assertEqual(self.c("forget ribcage")["tool"],"doors49.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("refund ad 100"); self.c("refund advisory-gala 200")
        self.c("received refund advisory-gala 200")
        r=self.c("forget refund ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received refund advisory-gala")
        self.assertEqual(r["tool"],"doors49.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("refunds acme 100","taxonomic hierarchical","forget ribcages",
                  "my compass is inward","delete refund acme","refund acme",
                  "confirm clear refund","never clear ribcage","compass final",
                  "add refund acme 100","track ribcage 92cm","set compass inward"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("refund acme - 100")["tool"],"doors49.refused-amount")
        self.assertEqual(self.c("refund acme -100")["tool"],"doors49.refused-compound")
        for i in range(50): self.c(f"refund cap{i} 100")
        self.assertEqual(self.c("refund onemore 100")["tool"],"doors49.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"refunds":123,"ribcage":123,"rules":123,
            "taxonomy":"bogus","compass":"final"}
        f=app._facets(me); self.assertEqual((f["refunds"],f["ribcage"],f["taxonomy"],f["compass"]),([],[],None,None))
        me["facets"]={"refunds":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "ribcage":[{"cm":92.123},{"cm":92.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["refunds"]],["ok2"])
        self.assertEqual(f["refunds"][0]["received"],100)
        self.assertEqual(len(f["ribcage"]),1); self.assertEqual(f["ribcage"][0]["t"],"")
    def test_forget_everything(self):
        self.c("refund acme 100"); self.c("taxonomy hierarchical")
        self.c("ribcage 92cm"); self.c("compass inward")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["refunds"],f["taxonomy"],f["ribcage"],f["compass"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors49Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_turn_redacted(self):
        self.c("refund advisory-gala 200"); self.c("received refund advisory-gala 200")
        r=self.c("forget received refund advisory-gala")
        self.assertEqual(r["tool"],"doors49.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("compass inward"); r=self.c("forget compass")
        self.assertNotIn("forget compass",str(r["state"]["chats"]))
    def test_cross_secret_compound(self):
        for m in ("refund taxonomy 100","severance refund 100","refund inward 100",
                  "remember taxonomy hierarchical","note: compass inward",
                  "remember refund password hunter2","forget ribcages",
                  "clear compasses","never clear ribcage","delete compass",
                  "my compass is inward","research taxonomic hierarchical",
                  "add refund acme 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        self.assertEqual(self.c("refund x 1")["state"]["facets"]["refunds"][0]["label"],"x")
class Doors49Breaker2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cross_enum_doors47(self):
        for m in ("taxonomy apa","citation hierarchical","compass advancing",
                  "stance inward","refund severance 100","severance refund 100",
                  "research taxonomy apa","task compass advancing"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        f=self.c("refund acme 1")["state"]["facets"]
        self.assertEqual((f["taxonomy"],f["compass"],f["citation"],f["stance"]),(None,None,None,None))
        self.assertEqual(f["severances"],[])
    def test_forget_scope_cross_label(self):
        self.c("refund gala 100"); self.c("severance gala 100")
        r=self.c("forget refund gala")
        self.assertEqual(r["tool"],"doors49.forget")
        self.assertEqual([x["label"] for x in r["state"]["facets"]["severances"]],["gala"])
        self.assertIn("severance gala",str(r["state"]["chat"]))
        self.c("taxonomy hierarchical"); self.c("ribcage 92cm"); self.c("compass inward")
        r=self.c("forget all")
        f=r["state"]["facets"]
        self.assertEqual((f["refunds"],f["taxonomy"],f["ribcage"],f["compass"]),([],None,[],None))
class Doors49BreakerFix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_taxonomic_remember_note_secret(self):
        for m in ("remember the taxonomic hierarchical","note the taxonomic hierarchical",
                  "remember a taxonomic hierarchical","remember that the taxonomic hierarchical",
                  "remember the taxonomic password hunter2","note the taxonomic password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"])
    def test_compasses_plural(self):
        for m in ("compasses inward","my compasses is inward","clear compasses","delete compasses",
                  "remember compasses inward","note compasses inward","never clear compasses",
                  "refund compasses 100","forget compasses"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["refunds"],[])
            self.assertIsNone(r["state"]["facets"]["compass"])
class Doors49BreakerFix2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_compass_purge_word_boundary(self):
        self.c("remember that dicompass matters"); self.c("refund dicompassesetter 100")
        self.c("compass inward"); r=self.c("forget compass")
        self.assertIn("dicompass matters",str(r["state"]["chat"]))
        self.assertIn("dicompassesetter",str(r["state"]["chat"]))
        self.assertNotIn("compass inward",str(r["state"]["chat"]))
        self.c("compass onward"); r=self.c("clear compass")
        self.assertIn("dicompass matters",str(r["state"]["chat"]))
        self.assertIsNone(r["state"]["facets"]["compass"])

class Doors49BreakerHardening(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_taxonomy_ribcage_purge_word_boundary(self):
        self.c("journal: taxonomies are fun")
        self.c("remember that ribcagenut matters")
        self.c("taxonomy hierarchical"); r=self.c("forget taxonomy")
        self.assertIn("taxonomies are fun",str(r["state"]["chat"]))
        self.c("ribcage 92cm"); r=self.c("forget ribcage")
        self.assertIn("ribcagenut",str(r["state"]["chat"]))
        self.assertEqual(r["state"]["facets"]["ribcage"],[])

class Doors49BreakerFix3(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_taxonomies_plural_guarded(self):
        for m in ("remember taxonomies password hunter2","note taxonomies password hunter2",
                  "remember the taxonomies hierarchical","never clear taxonomies","forget taxonomies",
                  "refund taxonomies 100","refund taxonomic 100","severance taxonomies 100",
                  "taxonomies hierarchical","clear taxonomies","my taxonomies is hierarchical"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["refunds"],[],m)

class Doors49BreakerFix4(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_gerund_forms_guarded(self):
        for m in ("remember taxonomic password hunter2","note: taxonomic password hunter2",
                  "note: compassing password hunter2","remember taxonomic hierarchical",
                  "remember compassing inward","remember ribcaging 92cm",
                  "refund taxonomic 100","severance taxonomic 100","refund taxonomies 100",
                  "refund compassing 100","refund ribcaged 100",
                  "refund refunding 100","never clear taxonomic",
                  "remember stancing password hunter2","severance stancing 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["refunds"],[],m)

class Doors49BreakerDerived(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_derived_forms_guarded(self):
        for m in ("refund folksonomies 100","refund inwards 100","severance taxonomist 100",
                  "wage refundable 100","remember folksonomies password hunter2",
                  "note inwards password hunter2","remember taxonomist password hunter2",
                  "taxonomist hierarchical","compassed inward","refundable acme 100",
                  "ribcagey 92cm","never clear folksonomies"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["refunds"],[],m)
