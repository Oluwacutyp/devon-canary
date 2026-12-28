import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors55(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_deposit_lifecycle(self):
        r=self.c("deposit acme 4000"); self.assertEqual(r["tool"],"doors55.deposit")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received deposit acme 1500")["reply"])
        self.assertEqual(self.c("received deposit acme 3000")["tool"],"doors55.refused-over")
        self.assertIn("Fully in",self.c("received deposit acme 2500")["reply"])
        self.assertEqual(self.c("deposit acme 1")["tool"],"doors55.deposit-dupe")
        self.assertEqual(r["state"]["facets"]["deposit_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("deposit bounty 100","bounty deposit 100","deposit heraldry 100",
                  "deposit password-hunter2 100","deposit ghp-abcdefghij 100","deposit sojourn 100",
                  "deposit ulna 100","deposit dwelling 100","deposit civic 100","deposit cartography 100",
                  "deposit humerus 100","deposit odyssey 100","allowance deposit 100",
                  "deposit escrow 100","deposit lexicography 100","deposit pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["deposits"],[],m)
    def test_never_confirm_own(self):
        self.c("deposit acme 100"); self.c("bounty acme 100")
        self.c("never received deposit"); self.c("never received bounty")
        self.assertEqual(self.c("received deposit acme 100")["tool"],"doors55.refused-rule")
        self.c("confirm received bounty acme 100")
        self.assertEqual(self.c("received deposit acme 100")["tool"],"doors55.refused-rule")
        self.assertIn("Fully in",self.c("confirm received deposit acme 100")["reply"])
    def test_heraldry_sojourn_guards(self):
        r=self.c("research heraldry familial")
        self.assertEqual(r["state"]["facets"]["heraldry"],"familial")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear heraldry"); self.c("task sojourn lingering"); self.c("never clear sojourn")
        self.assertIn("refused",self.c("clear heraldry")["tool"])
        self.assertIn("refused",self.c("forget sojourn")["tool"])
        self.assertEqual(self.c("heraldry civic")["tool"],"doors55.refused-rule")
        self.c("confirm clear sojourn")
        self.assertIsNone(self.c("confirm clear heraldry")["state"]["facets"]["heraldry"])
    def test_ulna(self):
        r=self.c("please ulna 25.5cm please"); self.assertEqual(r["tool"],"doors55.ulna")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("ulna 15cm")["tool"],"doors55.refused-range")
        self.assertEqual(self.c("ulna 25.123cm")["tool"],"doors55.refused-range")
        self.assertEqual(self.c("forget ulna")["state"]["facets"]["ulna"],[])
        self.assertEqual(self.c("forget ulna")["tool"],"doors55.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("deposit ad 100"); self.c("deposit advisory-gala 200")
        self.c("received deposit advisory-gala 200")
        r=self.c("forget deposit ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received deposit advisory-gala")
        self.assertEqual(r["tool"],"doors55.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("deposits acme 100","heraldical civic","forget ulnae",
                  "my sojourn is dwelling","delete deposit acme","deposit acme",
                  "confirm clear deposit","never clear ulna","sojourn final",
                  "add deposit acme 100","track ulna 25cm","set sojourn dwelling",
                  "heraldry topographic","cartography civic","sojourn roaming","odyssey dwelling",
                  "deposit topographic 100","bounty civic 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("deposit acme - 100")["tool"],"doors55.refused-amount")
        self.assertEqual(self.c("deposit acme -100")["tool"],"doors55.refused-compound")
        for i in range(50): self.c(f"deposit cap{i} 100")
        self.assertEqual(self.c("deposit onemore 100")["tool"],"doors55.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"deposits":123,"ulna":123,"rules":123,
            "heraldry":"bogus","sojourn":"final"}
        f=app._facets(me); self.assertEqual((f["deposits"],f["ulna"],f["heraldry"],f["sojourn"]),([],[],None,None))
        me["facets"]={"deposits":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "ulna":[{"cm":25.123},{"cm":25.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["deposits"]],["ok2"])
        self.assertEqual(f["deposits"][0]["received"],100)
        self.assertEqual(len(f["ulna"]),1); self.assertEqual(f["ulna"][0]["t"],"")
    def test_forget_everything(self):
        self.c("deposit acme 100"); self.c("heraldry civic")
        self.c("ulna 25cm"); self.c("sojourn dwelling")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["deposits"],f["heraldry"],f["ulna"],f["sojourn"]),([],None,[],None))
    def test_cross54_canonical_and_guards(self):
        self.assertEqual(self.c("bounty gala 100")["tool"],"doors54.bounty")
        self.assertEqual(self.c("research cartography chorographic")["state"]["facets"]["cartography"],"chorographic")
        self.assertEqual(self.c("humerus 30cm")["tool"],"doors54.humerus")
        self.assertEqual(self.c("task odyssey homecoming")["state"]["facets"]["odyssey"],"homecoming")
        for m in ("deposit bounty 100","bounty deposit 100","deposit cartography 100",
                  "bounty heraldry 100","deposit odyssey 100","bounty sojourn 100",
                  "deposit humerus 100","bounty ulna 100","deposit topographic 100",
                  "bounty civic 100","deposit roaming 100","bounty dwelling 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disojourn heraldries ulnanut notes")
        self.c("heraldry civic"); self.c("ulna 25cm"); self.c("sojourn dwelling")
        self.c("forget heraldry"); self.c("forget ulna"); self.c("forget sojourn")
        self.assertIn("disojourn",str(self.c("deposit acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("deposit advisory-gala 200"); self.c("received deposit advisory-gala 200")
        r=self.c("forget received deposit advisory-gala")
        self.assertEqual(r["tool"],"doors55.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("sojourn dwelling"); r=self.c("forget sojourn")
        self.assertNotIn("forget sojourn",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("deposits","deposited","depositing","depositor","heraldries","heraldic",
                  "heraldical","heraldically","civically","civicness","familially","familialness",
                  "ecclesiastically","ecclesiasticalness","ulnae","ulnar","ulnaing","ulnaed",
                  "sojourns","sojourned","sojourning","sojourner","dwellings","dwellingly",
                  "wanderings","wanderingly","linger","lingerings","lingeringly",
                  "deposits","depositment","depositage","depositee","depositlike","nondeposit",
                  "undeposited","intercivic","unfamilial","unecclesiastical","ulnass","ulnis",
                  "sojournlike","unsojourned","undwelling","unwandering","unlingering"):
            for m in (f"remember {w} password hunter2", f"deposit {w} 100", f"bounty {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["deposits"],[],m)
    def test_breaker55_derived(self):
        for w in ("civics","depositiful","depositiing","depositiless","depositilike","nondepositi",
                  "ecclesiasticer","ecclesiasticise","ecclesiasticism","ecclesiasticist","ecclesiasticize",
                  "ecclesiasticness","ecclesiasticology","ecclesiasticy","sojournd","sojourne","sojourneed",
                  "sojourneing","sojournelike","sojournered","sojournering","sojournerlike","unlinger",
                  "ecclesiasticical","ecclesiasticically","heraldies","heraldy","lingerd","ulni","ulnus"):
            for m in (f"remember {w} password hunter2", f"deposit {w} 100", f"bounty {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["deposits"],[],m)
if __name__=="__main__": unittest.main()
