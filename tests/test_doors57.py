import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors57(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_levy_lifecycle(self):
        r=self.c("levy acme 4000"); self.assertEqual(r["tool"],"doors57.levy")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received levy acme 1500")["reply"])
        self.assertEqual(self.c("received levy acme 3000")["tool"],"doors57.refused-over")
        self.assertIn("Fully in",self.c("received levy acme 2500")["reply"])
        self.assertEqual(self.c("levy acme 1")["tool"],"doors57.levy-dupe")
        self.assertEqual(r["state"]["facets"]["levy_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("levy tariff 100","tariff levy 100","levy sigillography 100",
                  "levy password-hunter2 100","levy ghp-abcdefghij 100","levy retreat 100",
                  "levy tibia 100","levy solitary 100","levy monastic 100","levy numismatics 100",
                  "levy fibula 100","levy sabbatical 100","allowance levy 100",
                  "levy escrow 100","levy lexicography 100","levy pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["levies"],[],m)
    def test_never_confirm_own(self):
        self.c("levy acme 100"); self.c("tariff acme 100")
        self.c("never received levy"); self.c("never received tariff")
        self.assertEqual(self.c("received levy acme 100")["tool"],"doors57.refused-rule")
        self.c("confirm received tariff acme 100")
        self.assertEqual(self.c("received levy acme 100")["tool"],"doors57.refused-rule")
        self.assertIn("Fully in",self.c("confirm received levy acme 100")["reply"])
    def test_sigillography_retreat_guards(self):
        r=self.c("research sigillography municipal")
        self.assertEqual(r["state"]["facets"]["sigillography"],"municipal")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear sigillography"); self.c("task retreat communal"); self.c("never clear retreat")
        self.assertIn("refused",self.c("clear sigillography")["tool"])
        self.assertIn("refused",self.c("forget retreat")["tool"])
        self.assertEqual(self.c("sigillography monastic")["tool"],"doors57.refused-rule")
        self.c("confirm clear retreat")
        self.assertIsNone(self.c("confirm clear sigillography")["state"]["facets"]["sigillography"])
    def test_tibia(self):
        r=self.c("please tibia 38.5cm please"); self.assertEqual(r["tool"],"doors57.tibia")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("tibia 20cm")["tool"],"doors57.refused-range")
        self.assertEqual(self.c("tibia 38.123cm")["tool"],"doors57.refused-range")
        self.assertEqual(self.c("forget tibia")["state"]["facets"]["tibia"],[])
        self.assertEqual(self.c("forget tibia")["tool"],"doors57.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("levy ad 100"); self.c("levy advisory-gala 200")
        self.c("received levy advisory-gala 200")
        r=self.c("forget levy ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received levy advisory-gala")
        self.assertEqual(r["tool"],"doors57.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("levies acme 100","sigillographic monastic","forget tibiae",
                  "my retreat is solitary","delete levy acme","levy acme",
                  "confirm clear levy","never clear tibia","retreat final",
                  "add levy acme 100","track tibia 38cm","set retreat solitary",
                  "sigillography ancient","numismatics monastic","retreat studying",
                  "sabbatical solitary","levy ancient 100","tariff monastic 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("levy acme - 100")["tool"],"doors57.refused-amount")
        self.assertEqual(self.c("levy acme -100")["tool"],"doors57.refused-compound")
        for i in range(50): self.c(f"levy cap{i} 100")
        self.assertEqual(self.c("levy onemore 100")["tool"],"doors57.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"levies":123,"tibia":123,"rules":123,
            "sigillography":"bogus","retreat":"final"}
        f=app._facets(me); self.assertEqual((f["levies"],f["tibia"],f["sigillography"],f["retreat"]),([],[],None,None))
        me["facets"]={"levies":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "tibia":[{"cm":38.123},{"cm":38.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["levies"]],["ok2"])
        self.assertEqual(f["levies"][0]["received"],100)
        self.assertEqual(len(f["tibia"]),1); self.assertEqual(f["tibia"][0]["t"],"")
    def test_forget_everything(self):
        self.c("levy acme 100"); self.c("sigillography monastic")
        self.c("tibia 38cm"); self.c("retreat solitary")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["levies"],f["sigillography"],f["tibia"],f["retreat"]),([],None,[],None))
    def test_cross56_canonical_and_guards(self):
        self.assertEqual(self.c("tariff gala 100")["tool"],"doors56.tariff")
        self.assertEqual(self.c("research numismatics medieval")["state"]["facets"]["numismatics"],"medieval")
        self.assertEqual(self.c("fibula 38cm")["tool"],"doors56.fibula")
        self.assertEqual(self.c("task sabbatical exploring")["state"]["facets"]["sabbatical"],"exploring")
        for m in ("levy tariff 100","tariff levy 100","levy numismatics 100",
                  "tariff sigillography 100","levy sabbatical 100","tariff retreat 100",
                  "levy fibula 100","tariff tibia 100","levy ancient 100",
                  "tariff monastic 100","levy studying 100","tariff solitary 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disretreat sigillographys tibianut notes")
        self.c("sigillography monastic"); self.c("tibia 38cm"); self.c("retreat solitary")
        self.c("forget sigillography"); self.c("forget tibia"); self.c("forget retreat")
        self.assertIn("disretreat",str(self.c("levy acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("levy advisory-gala 200"); self.c("received levy advisory-gala 200")
        r=self.c("forget received levy advisory-gala")
        self.assertEqual(r["tool"],"doors57.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("retreat solitary"); r=self.c("forget retreat")
        self.assertNotIn("forget retreat",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("levies","levied","levying","levier","sigillographies","sigillographic",
                  "sigillographical","sigillographically","monastically","monasticness","municipally","municipalness",
                  "royally","royalness","tibiae","tibial","tibiaing","tibiaed",
                  "retreats","retreated","retreating","retreater","solitarys","solitaryly",
                  "guideds","guidedly","guide","communals","communally",
                  "levyment","levyage","levyee","levylike","nonlevy",
                  "unlevied","intermonastic","unmunicipal","unroyal","tibiass","tibiis",
                  "retreatlike","unretreated","unsolitary","unguided","uncommunal"):
            for m in (f"remember {w} password hunter2", f"levy {w} 100", f"tariff {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["levies"],[],m)
    def test_breaker57_derived(self):
        for w in ('commun', 'communable', 'commund', 'communed', 'communer', 'communerd', 'communers', 'communing', 'communs', 'guid', 'guidable', 'guideed', 'guideer', 'guideers', 'guideing', 'guids', 'intercommuning', 'interguideing', 'intersigillographics', 'intersolitaring', 'levifulness', 'levyiing', 'levyor', 'levyors', 'noncommuning', 'nonguideing', 'nonsigillographics', 'nonsolitaring', 'overcommuning', 'recommun', 'recommuning', 'reguideing', 'resigillographics', 'resolitar', 'resolitaring', 'retreatd', 'retreate', 'retreateages', 'retreateed', 'retreateer', 'retreatehood', 'retreateing', 'retreatelike', 'retreaterages', 'retreatered', 'retreaterer', 'retreaterers', 'retreaterhood', 'retreatering', 'retreaterlike', 'retreaterwise', 'retreatewise', 'retreatical', 'retreatically', 'retreaties', 'retreatologies', 'retreatologist', 'retreatology', 'royalical', 'royalically', 'royalies', 'royalologies', 'royalology', 'sigillographed', 'sigillographicable', 'sigillographicage', 'sigillographicages', 'sigillographicals', 'sigillographicate', 'sigillographicated', 'sigillographicating', 'sigillographication', 'sigillographicbound', 'sigillographiced', 'sigillographicee', 'sigillographicees', 'sigillographicence', 'sigillographicent', 'sigillographicer', 'sigillographicers', 'sigillographices', 'sigillographicful', 'sigillographicfully', 'sigillographichood', 'sigillographicible', 'sigillographicing', 'sigillographicise', 'sigillographicised', 'sigillographicising', 'sigillographicism', 'sigillographicist', 'sigillographicistic', 'sigillographicists', 'sigillographicity', 'sigillographicize', 'sigillographicized', 'sigillographicizing', 'sigillographicless', 'sigillographiclike', 'sigillographicly', 'sigillographicment', 'sigillographicments', 'sigillographicness', 'sigillographicous', 'sigillographicously', 'sigillographics', 'sigillographicwise', 'sigillographicy', 'sigillographise', 'sigillographised', 'sigillographising', 'sigillographistic', 'sigillographists', 'sigillographize', 'sigillographized', 'sigillographizing', 'sigillographries', 'sigillographry', 'solitar', 'solitarable', 'solitared', 'solitarer', 'solitarers', 'solitari', 'solitaring', 'solitars', 'tibials', 'tibiar', 'tibiars', 'tibiulate', 'tibiulation', 'uncommun', 'uncommund', 'uncommuned', 'uncommuning', 'unguideed', 'unguideing', 'unsigillographics', 'unsolitared', 'unsolitaring'):
            for m in (f"remember {w} password hunter2", f"levy {w} 100", f"tariff {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["levies"],[],m)
if __name__=="__main__": unittest.main()
