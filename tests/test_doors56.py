import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors56(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_tariff_lifecycle(self):
        r=self.c("tariff acme 4000"); self.assertEqual(r["tool"],"doors56.tariff")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received tariff acme 1500")["reply"])
        self.assertEqual(self.c("received tariff acme 3000")["tool"],"doors56.refused-over")
        self.assertIn("Fully in",self.c("received tariff acme 2500")["reply"])
        self.assertEqual(self.c("tariff acme 1")["tool"],"doors56.tariff-dupe")
        self.assertEqual(r["state"]["facets"]["tariff_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("tariff deposit 100","deposit tariff 100","tariff numismatics 100",
                  "tariff password-hunter2 100","tariff ghp-abcdefghij 100","tariff sabbatical 100",
                  "tariff fibula 100","tariff studying 100","tariff ancient 100","tariff heraldry 100",
                  "tariff ulna 100","tariff sojourn 100","allowance tariff 100",
                  "tariff escrow 100","tariff lexicography 100","tariff pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["tariffs"],[],m)
    def test_never_confirm_own(self):
        self.c("tariff acme 100"); self.c("deposit acme 100")
        self.c("never received tariff"); self.c("never received deposit")
        self.assertEqual(self.c("received tariff acme 100")["tool"],"doors56.refused-rule")
        self.c("confirm received deposit acme 100")
        self.assertEqual(self.c("received tariff acme 100")["tool"],"doors56.refused-rule")
        self.assertIn("Fully in",self.c("confirm received tariff acme 100")["reply"])
    def test_numismatics_sabbatical_guards(self):
        r=self.c("research numismatics medieval")
        self.assertEqual(r["state"]["facets"]["numismatics"],"medieval")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear numismatics"); self.c("task sabbatical exploring"); self.c("never clear sabbatical")
        self.assertIn("refused",self.c("clear numismatics")["tool"])
        self.assertIn("refused",self.c("forget sabbatical")["tool"])
        self.assertEqual(self.c("numismatics ancient")["tool"],"doors56.refused-rule")
        self.c("confirm clear sabbatical")
        self.assertIsNone(self.c("confirm clear numismatics")["state"]["facets"]["numismatics"])
    def test_fibula(self):
        r=self.c("please fibula 38.5cm please"); self.assertEqual(r["tool"],"doors56.fibula")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("fibula 20cm")["tool"],"doors56.refused-range")
        self.assertEqual(self.c("fibula 38.123cm")["tool"],"doors56.refused-range")
        self.assertEqual(self.c("forget fibula")["state"]["facets"]["fibula"],[])
        self.assertEqual(self.c("forget fibula")["tool"],"doors56.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("tariff ad 100"); self.c("tariff advisory-gala 200")
        self.c("received tariff advisory-gala 200")
        r=self.c("forget tariff ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received tariff advisory-gala")
        self.assertEqual(r["tool"],"doors56.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("tariffs acme 100","heraldical ancient","forget fibulae",
                  "my sabbatical is studying","delete tariff acme","tariff acme",
                  "confirm clear tariff","never clear fibula","sabbatical final",
                  "add tariff acme 100","track fibula 38cm","set sabbatical studying",
                  "numismatics civic","heraldry ancient","sabbatical dwelling","sojourn studying",
                  "tariff civic 100","deposit ancient 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("tariff acme - 100")["tool"],"doors56.refused-amount")
        self.assertEqual(self.c("tariff acme -100")["tool"],"doors56.refused-compound")
        for i in range(50): self.c(f"tariff cap{i} 100")
        self.assertEqual(self.c("tariff onemore 100")["tool"],"doors56.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"tariffs":123,"fibula":123,"rules":123,
            "numismatics":"bogus","sabbatical":"final"}
        f=app._facets(me); self.assertEqual((f["tariffs"],f["fibula"],f["numismatics"],f["sabbatical"]),([],[],None,None))
        me["facets"]={"tariffs":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "fibula":[{"cm":38.123},{"cm":38.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["tariffs"]],["ok2"])
        self.assertEqual(f["tariffs"][0]["received"],100)
        self.assertEqual(len(f["fibula"]),1); self.assertEqual(f["fibula"][0]["t"],"")
    def test_forget_everything(self):
        self.c("tariff acme 100"); self.c("numismatics ancient")
        self.c("fibula 38cm"); self.c("sabbatical studying")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["tariffs"],f["numismatics"],f["fibula"],f["sabbatical"]),([],None,[],None))
    def test_cross55_canonical_and_guards(self):
        self.assertEqual(self.c("deposit gala 100")["tool"],"doors55.deposit")
        self.assertEqual(self.c("research heraldry familial")["state"]["facets"]["heraldry"],"familial")
        self.assertEqual(self.c("ulna 25cm")["tool"],"doors55.ulna")
        self.assertEqual(self.c("task sojourn lingering")["state"]["facets"]["sojourn"],"lingering")
        for m in ("tariff deposit 100","deposit tariff 100","tariff heraldry 100",
                  "deposit numismatics 100","tariff sojourn 100","deposit sabbatical 100",
                  "tariff ulna 100","deposit fibula 100","tariff civic 100",
                  "deposit ancient 100","tariff dwelling 100","deposit studying 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disabbatical numismaticses fibulanut notes")
        self.c("numismatics ancient"); self.c("fibula 38cm"); self.c("sabbatical studying")
        self.c("forget numismatics"); self.c("forget fibula"); self.c("forget sabbatical")
        self.assertIn("disabbatical",str(self.c("tariff acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("tariff advisory-gala 200"); self.c("received tariff advisory-gala 200")
        r=self.c("forget received tariff advisory-gala")
        self.assertEqual(r["tool"],"doors56.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("sabbatical studying"); r=self.c("forget sabbatical")
        self.assertNotIn("forget sabbatical",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("tariffs","tariffed","tariffing","tariffer","numismaticses","numismatic",
                  "numismatical","numismatically","anciently","ancientness","medievally","medievalness",
                  "modernly","modernness","fibulae","fibular","fibulaing","fibulaed",
                  "sabbaticals","sabbaticaled","sabbaticaling","sabbaticaler","studyings","studyingly",
                  "travelings","travelingly","explore","explorings","exploringly",
                  "tariffs","tariffment","tariffage","tariffee","tarifflike","nontariff",
                  "untariffed","interancient","unmedieval","unmodern","fibulass","fibulis",
                  "sabbaticallike","unsabbaticaled","unstudying","untraveling","unexploring"):
            for m in (f"remember {w} password hunter2", f"tariff {w} 100", f"deposit {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["tariffs"],[],m)
    def test_breaker56_derived(self):
        for w in ('exploreable', 'exploreed', 'exploreer', 'exploreers', 'exploreing', 'fibulars', 'fibululate', 'fibululation', 'interexploreing', 'modernies', 'nonexploreing', 'numismatise', 'numismatised', 'numismatising', 'numismatistic', 'numismatize', 'numismatized', 'numismatizing', 'numismatriable', 'numismatriage', 'numismatriages', 'numismatrial', 'numismatrially', 'numismatrials', 'numismatriate', 'numismatriated', 'numismatriating', 'numismatriation', 'numismatribound', 'numismatried', 'numismatriee', 'numismatriees', 'numismatrience', 'numismatrient', 'numismatrier', 'numismatriers', 'numismatries', 'numismatriful', 'numismatrifully', 'numismatrihood', 'numismatriible', 'numismatriing', 'numismatriise', 'numismatriised', 'numismatriising', 'numismatriism', 'numismatriist', 'numismatriistic', 'numismatriists', 'numismatriity', 'numismatriize', 'numismatriized', 'numismatriizing', 'numismatriless', 'numismatrilike', 'numismatrily', 'numismatriment', 'numismatriments', 'numismatriness', 'numismatrious', 'numismatriously', 'numismatris', 'numismatriwise', 'numismatriy', 'numismatry', 'overexploreing', 'reexploreing', 'sabbatic', 'sabbaticer', 'sabbaticers', 'sabbaticical', 'sabbaticically', 'sabbaticies', 'sabbaticise', 'sabbaticised', 'sabbaticising', 'sabbaticism', 'sabbaticist', 'sabbaticistic', 'sabbaticists', 'sabbaticize', 'sabbaticized', 'sabbaticizing', 'sabbaticness', 'sabbaticologies', 'sabbaticologist', 'sabbaticology', 'sabbatics', 'sabbaticy', 'studi', 'studiable', 'studier', 'studiers', 'studiing', 'studis', 'studiy', 'studyed', 'studys', 'tariffor', 'tariffors', 'travell', 'travellable', 'travelling', 'travells', 'unexploreed', 'unexploreing', 'unstudyed'):
            for m in (f"remember {w} password hunter2", f"tariff {w} 100", f"deposit {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["tariffs"],[],m)
if __name__=="__main__": unittest.main()
