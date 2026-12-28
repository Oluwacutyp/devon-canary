import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors48(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_severance_lifecycle(self):
        r=self.c("severance acme 4000"); self.assertEqual(r["tool"],"doors48.severance")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received severance acme 1500")["reply"])
        self.assertEqual(self.c("received severance acme 3000")["tool"],"doors48.refused-over")
        self.assertIn("Fully in",self.c("received severance acme 2500")["reply"])
        self.assertEqual(self.c("severance acme 1")["tool"],"doors48.severance-dupe")
        self.assertEqual(r["state"]["facets"]["severance_expected_total"],4000)
    def test_reserved_secret_cross(self):
        for m in ("severance wage 100","wage severance 100","severance citation 100",
                  "severance password-hunter2 100","severance ghp-abcdefghij 100","severance stances 100",
                  "severance chest 100","severance advancing 100","severance apa 100","severance sampling 100",
                  "severance hip 100","severance orientation 100","allowance severance 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["severances"],[])
    def test_never_confirm_own(self):
        self.c("severance acme 100"); self.c("wage acme 100")
        self.c("never received severance"); self.c("never received wage")
        self.assertEqual(self.c("received severance acme 100")["tool"],"doors48.refused-rule")
        self.c("confirm received wage acme 100")
        self.assertEqual(self.c("received severance acme 100")["tool"],"doors48.refused-rule")
        self.assertIn("Fully in",self.c("confirm received severance acme 100")["reply"])
    def test_citation_stance_guards(self):
        r=self.c("research citation mla")
        self.assertEqual(r["state"]["facets"]["citation"],"mla")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear citation"); self.c("task stance retreating"); self.c("never clear stance")
        self.assertIn("refused",self.c("clear citation")["tool"])
        self.assertIn("refused",self.c("forget stance")["tool"])
        self.assertEqual(self.c("citation apa")["tool"],"doors48.refused-rule")
        self.c("confirm clear stance")
        self.assertIsNone(self.c("confirm clear citation")["state"]["facets"]["citation"])
    def test_chest(self):
        r=self.c("please chest 98.5cm please"); self.assertEqual(r["tool"],"doors48.chest")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("chest 5cm")["tool"],"doors48.refused-range")
        self.assertEqual(self.c("chest 98.123cm")["tool"],"doors48.refused-range")
        self.assertEqual(self.c("forget chest")["state"]["facets"]["chest"],[])
        self.assertEqual(self.c("forget chest")["tool"],"doors48.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("severance ad 100"); self.c("severance advisory-gala 200")
        self.c("received severance advisory-gala 200")
        r=self.c("forget severance ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received severance advisory-gala")
        self.assertEqual(r["tool"],"doors48.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("severances acme 100","cite apa","forget chests",
                  "my stance is advancing","delete severance acme","severance acme",
                  "confirm clear severance","never clear chest","stance final",
                  "add severance acme 100","track chest 98cm","set stance advancing"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("severance acme - 100")["tool"],"doors48.refused-amount")
        self.assertEqual(self.c("severance acme -100")["tool"],"doors48.refused-compound")
        for i in range(50): self.c(f"severance cap{i} 100")
        self.assertEqual(self.c("severance onemore 100")["tool"],"doors48.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"severances":123,"chest":123,"rules":123,
            "citation":"bogus","stance":"final"}
        f=app._facets(me); self.assertEqual((f["severances"],f["chest"],f["citation"],f["stance"]),([],[],None,None))
        me["facets"]={"severances":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "chest":[{"cm":98.123},{"cm":98.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["severances"]],["ok2"])
        self.assertEqual(f["severances"][0]["received"],100)
        self.assertEqual(len(f["chest"]),1); self.assertEqual(f["chest"][0]["t"],"")
    def test_forget_everything(self):
        self.c("severance acme 100"); self.c("citation apa")
        self.c("chest 98cm"); self.c("stance advancing")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["severances"],f["citation"],f["chest"],f["stance"]),([],None,[],None))
if __name__=="__main__": unittest.main()
class Doors48Breaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_forget_turn_redacted(self):
        self.c("severance advisory-gala 200"); self.c("received severance advisory-gala 200")
        r=self.c("forget received severance advisory-gala")
        self.assertEqual(r["tool"],"doors48.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("stance advancing"); r=self.c("forget stance")
        self.assertNotIn("forget stance",str(r["state"]["chats"]))
    def test_cross_secret_compound(self):
        for m in ("severance citation 100","wage severance 100","severance advancing 100",
                  "remember citation apa","note: stance advancing",
                  "remember severance password hunter2","forget chests",
                  "clear stances","never clear chest","delete stance",
                  "my stance is advancing","research cite apa",
                  "add severance acme 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
        self.assertEqual(self.c("severance x 1")["state"]["facets"]["severances"][0]["label"],"x")
class Doors48Breaker2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cross_enum_doors47(self):
        for m in ("citation systematic","sampling apa","stance widening",
                  "orientation advancing","severance wage 100","wage severance 100",
                  "research citation systematic","task stance widening"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        f=self.c("severance acme 1")["state"]["facets"]
        self.assertEqual((f["citation"],f["stance"],f["sampling"],f["orientation"]),(None,None,None,None))
        self.assertEqual(f["wages"],[])
    def test_forget_scope_cross_label(self):
        self.c("severance gala 100"); self.c("wage gala 100")
        r=self.c("forget severance gala")
        self.assertEqual(r["tool"],"doors48.forget")
        self.assertEqual([x["label"] for x in r["state"]["facets"]["wages"]],["gala"])
        self.assertIn("wage gala",str(r["state"]["chat"]))
        self.c("citation apa"); self.c("chest 98cm"); self.c("stance advancing")
        r=self.c("forget all")
        f=r["state"]["facets"]
        self.assertEqual((f["severances"],f["citation"],f["chest"],f["stance"]),([],None,[],None))
class Doors48BreakerFix(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_cite_remember_note_secret(self):
        for m in ("remember the cite apa","note the cite apa",
                  "remember a cite apa","remember that the cite apa",
                  "remember the cite password hunter2","note the cite password hunter2"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"])
    def test_stances_plural(self):
        for m in ("stances advancing","my stances is advancing","clear stances","delete stances",
                  "remember stances advancing","note stances advancing","never clear stances",
                  "severance stances 100","forget stances"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["severances"],[])
            self.assertIsNone(r["state"]["facets"]["stance"])
class Doors48BreakerFix2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_stance_purge_word_boundary(self):
        self.c("remember that distance matters"); self.c("severance distancesetter 100")
        self.c("stance advancing"); r=self.c("forget stance")
        self.assertIn("distance matters",str(r["state"]["chat"]))
        self.assertIn("distancesetter",str(r["state"]["chat"]))
        self.assertNotIn("stance advancing",str(r["state"]["chat"]))
        self.c("stance retreating"); r=self.c("clear stance")
        self.assertIn("distance matters",str(r["state"]["chat"]))
        self.assertIsNone(r["state"]["facets"]["stance"])

class Doors48BreakerHardening(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_citation_chest_purge_word_boundary(self):
        self.c("journal: citations are fun")
        self.c("remember that chestnut matters")
        self.c("citation apa"); r=self.c("forget citation")
        self.assertIn("citations are fun",str(r["state"]["chat"]))
        self.c("chest 98cm"); r=self.c("forget chest")
        self.assertIn("chestnut",str(r["state"]["chat"]))
        self.assertEqual(r["state"]["facets"]["chest"],[])

class Doors48BreakerFix3(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_citations_plural_guarded(self):
        for m in ("remember citations password hunter2","note citations password hunter2",
                  "remember the citations apa","never clear citations","forget citations",
                  "severance citations 100","severance cited 100","wage citations 100",
                  "citations apa","clear citations","my citations is apa"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["severances"],[],m)

class Doors48BreakerFix4(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_gerund_forms_guarded(self):
        for m in ("remember citing password hunter2","note: citing password hunter2",
                  "note: stancing password hunter2","remember citing apa",
                  "remember stancing advancing","remember chesting 98cm",
                  "severance citing 100","wage citing 100","severance citings 100",
                  "severance stancing 100","severance chested 100",
                  "severance severancing 100","never clear citing",
                  "remember orienting password hunter2","wage orienting 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertNotIn("hunter2",r["reply"],m)
            self.assertEqual(r["state"]["facets"]["severances"],[],m)
