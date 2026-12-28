import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors59(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_premium_lifecycle(self):
        r=self.c("premium acme 4000"); self.assertEqual(r["tool"],"doors59.premium")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received premium acme 1500")["reply"])
        self.assertEqual(self.c("received premium acme 3000")["tool"],"doors59.refused-over")
        self.assertIn("Fully in",self.c("received premium acme 2500")["reply"])
        self.assertEqual(self.c("premium acme 1")["tool"],"doors59.premium-dupe")
        self.assertEqual(r["state"]["facets"]["premium_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("premium surcharge 100","surcharge premium 100","premium genealogy 100",
                  "premium password-hunter2 100","premium ghp-abcdefghij 100","premium respite 100",
                  "premium patella 100","premium serene 100","premium maternal 100","premium vexillology 100",
                  "premium femur 100","premium furlough 100","allowance premium 100",
                  "premium escrow 100","premium lexicography 100","premium pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["premiums"],[],m)
    def test_never_confirm_own(self):
        self.c("premium acme 100"); self.c("surcharge acme 100")
        self.c("never received premium"); self.c("never received surcharge")
        self.assertEqual(self.c("received premium acme 100")["tool"],"doors59.refused-rule")
        self.c("confirm received surcharge acme 100")
        self.assertEqual(self.c("received premium acme 100")["tool"],"doors59.refused-rule")
        self.assertIn("Fully in",self.c("confirm received premium acme 100")["reply"])
    def test_genealogy_respite_guards(self):
        r=self.c("research genealogy paternal")
        self.assertEqual(r["state"]["facets"]["genealogy"],"paternal")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear genealogy"); self.c("task respite meditative"); self.c("never clear respite")
        self.assertIn("refused",self.c("clear genealogy")["tool"])
        self.assertIn("refused",self.c("forget respite")["tool"])
        self.assertEqual(self.c("genealogy maternal")["tool"],"doors59.refused-rule")
        self.c("confirm clear respite")
        self.assertIsNone(self.c("confirm clear genealogy")["state"]["facets"]["genealogy"])
    def test_patella(self):
        r=self.c("please patella 5.5cm please"); self.assertEqual(r["tool"],"doors59.patella")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("patella 20cm")["tool"],"doors59.refused-range")
        self.assertEqual(self.c("patella 5.123cm")["tool"],"doors59.refused-range")
        self.assertEqual(self.c("forget patella")["state"]["facets"]["patella"],[])
        self.assertEqual(self.c("forget patella")["tool"],"doors59.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("premium ad 100"); self.c("premium advisory-gala 200")
        self.c("received premium advisory-gala 200")
        r=self.c("forget premium ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received premium advisory-gala")
        self.assertEqual(r["tool"],"doors59.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("premiums acme 100","genealogical maternal","forget patellae",
                  "my respite is serene","delete premium acme","premium acme",
                  "confirm clear premium","never clear patella","respite final",
                  "add premium acme 100","track patella 5cm","set respite serene",
                  "genealogy naval","vexillology maternal","respite recovering",
                  "furlough serene","premium naval 100","surcharge maternal 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("premium acme - 100")["tool"],"doors59.refused-amount")
        self.assertEqual(self.c("premium acme -100")["tool"],"doors59.refused-compound")
        for i in range(50): self.c(f"premium cap{i} 100")
        self.assertEqual(self.c("premium onemore 100")["tool"],"doors59.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"premiums":123,"patella":123,"rules":123,
            "genealogy":"bogus","respite":"final"}
        f=app._facets(me); self.assertEqual((f["premiums"],f["patella"],f["genealogy"],f["respite"]),([],[],None,None))
        me["facets"]={"premiums":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "patella":[{"cm":5.123},{"cm":5.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["premiums"]],["ok2"])
        self.assertEqual(f["premiums"][0]["received"],100)
        self.assertEqual(len(f["patella"]),1); self.assertEqual(f["patella"][0]["t"],"")
    def test_forget_everything(self):
        self.c("premium acme 100"); self.c("genealogy maternal")
        self.c("patella 5cm"); self.c("respite serene")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["premiums"],f["genealogy"],f["patella"],f["respite"]),([],None,[],None))
    def test_cross58_canonical_and_guards(self):
        self.assertEqual(self.c("surcharge gala 100")["tool"],"doors58.surcharge")
        self.assertEqual(self.c("research vexillology regimental")["state"]["facets"]["vexillology"],"regimental")
        self.assertEqual(self.c("femur 38cm")["tool"],"doors58.femur")
        self.assertEqual(self.c("task furlough reflecting")["state"]["facets"]["furlough"],"reflecting")
        for m in ("premium surcharge 100","surcharge premium 100","premium vexillology 100",
                  "surcharge genealogy 100","premium furlough 100","surcharge respite 100",
                  "premium femur 100","surcharge patella 100","premium naval 100",
                  "surcharge maternal 100","premium recovering 100","surcharge serene 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disrespite genealogys patellanut notes")
        self.c("genealogy maternal"); self.c("patella 5cm"); self.c("respite serene")
        self.c("forget genealogy"); self.c("forget patella"); self.c("forget respite")
        self.assertIn("disrespite",str(self.c("premium acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("premium advisory-gala 200"); self.c("received premium advisory-gala 200")
        r=self.c("forget received premium advisory-gala")
        self.assertEqual(r["tool"],"doors59.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("respite serene"); r=self.c("forget respite")
        self.assertNotIn("forget respite",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("premiums","premiumd","premiuming","premiumr","genealogies","genealogical",
                  "genealogically","maternally","maternalness","paternally","paternalness",
                  "adoptively","adoptiveness","patellae","patellael","patellaing","patellaed",
                  "respites","respiteed","respiteing","respiteer","serenes","serenely",
                  "tranquils","tranquilly","tranquil","meditatives","meditatively",
                  "premiumment","premiumage","premiumee","premiumlike","nonpremium",
                  "unpremiumd","intermaternal","unpaternal","unadoptive","patellass","patellis",
                  "respitelike","unrespiteed","unserene","untranquil","unmeditative"):
            for m in (f"remember {w} password hunter2", f"premium {w} 100", f"surcharge {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["premiums"],[],m)
    def test_breaker59_derived(self):
        for w in ('adoptiv', 'adoptivical', 'adoptivically', 'adoptivies', 'adoptivologies', 'adoptivologist', 'adoptivology', 'downmeditat', 'downmeditativ', 'infrapatellal', 'infrapatellar', 'interadoptiv', 'intermeditating', 'intermeditativing', 'interpremia', 'interserening', 'intertranquiling', 'meditat', 'meditatable', 'meditatal', 'meditatally', 'meditatals', 'meditataround', 'meditatd', 'meditated', 'meditater', 'meditaterd', 'meditaters', 'meditating', 'meditatingly', 'meditatingness', 'meditation', 'meditationable', 'meditationage', 'meditationages', 'meditational', 'meditationally', 'meditationals', 'meditationate', 'meditationated', 'meditationating', 'meditationation', 'meditationbound', 'meditationed', 'meditationee', 'meditationees', 'meditationence', 'meditationent', 'meditationer', 'meditationers', 'meditationes', 'meditationful', 'meditationfully', 'meditationhood', 'meditationible', 'meditationing', 'meditationise', 'meditationised', 'meditationising', 'meditationism', 'meditationist', 'meditationistic', 'meditationists', 'meditationity', 'meditationize', 'meditationized', 'meditationizing', 'meditationless', 'meditationlike', 'meditationly', 'meditationment', 'meditationments', 'meditationness', 'meditationous', 'meditationously', 'meditations', 'meditationwise', 'meditationy', 'meditativ', 'meditativaround', 'meditativd', 'meditativingly', 'meditativingness', 'meditativover', 'meditatover', 'meditats', 'nonadoptiv', 'nonmeditating', 'nonmeditativing', 'nonpremia', 'nonserening', 'nontranquiling', 'overmeditating', 'overmeditativing', 'patellad', 'patellaelike', 'patellal', 'patellally', 'patellals', 'patellance', 'patellant', 'patellar', 'patellaress', 'patellarly', 'patellars', 'postadoptiv', 'preadoptiv', 'premia', 'premiume', 'readoptiv', 'readoptiving', 'remeditat', 'remeditating', 'remeditativ', 'remeditativing', 'reseren', 'reserening', 'respiterages', 'respitered', 'respiterer', 'respiterers', 'respiterhood', 'respitering', 'respiterlike', 'respiterwise', 'seren', 'sereni', 'serenier', 'serenies', 'sereniing', 'serenily', 'sereniness', 'sereningly', 'sereningness', 'sereniti', 'serenitiable', 'serenitiage', 'serenitiages', 'serenitial', 'serenitially', 'serenitials', 'serenitiate', 'serenitiated', 'serenitiating', 'serenitiation', 'serenitibound', 'serenitied', 'serenitiee', 'serenitiees', 'serenitience', 'serenitient', 'serenitier', 'serenitiers', 'serenities', 'serenitiful', 'serenitifully', 'serenitihood', 'serenitiible', 'serenitiing', 'serenitiise', 'serenitiised', 'serenitiising', 'serenitiism', 'serenitiist', 'serenitiistic', 'serenitiists', 'serenitiity', 'serenitiize', 'serenitiized', 'serenitiizing', 'serenitiless', 'serenitilike', 'serenitily', 'serenitiment', 'serenitiments', 'serenitiness', 'serenitious', 'serenitiously', 'serenitis', 'serenitiwise', 'serenitiy', 'serenityable', 'serenityage', 'serenityages', 'serenityal', 'serenityally', 'serenityals', 'serenityate', 'serenityated', 'serenityating', 'serenityation', 'serenitybound', 'serenityed', 'serenityee', 'serenityees', 'serenityence', 'serenityent', 'serenityer', 'serenityers', 'serenityes', 'serenityful', 'serenityfully', 'serenityhood', 'serenityible', 'serenitying', 'serenityise', 'serenityised', 'serenityising', 'serenityism', 'serenityist', 'serenityistic', 'serenityists', 'serenityity', 'serenityize', 'serenityized', 'serenityizing', 'serenityless', 'serenitylike', 'serenityly', 'serenityment', 'serenityments', 'serenityness', 'serenityous', 'serenityously', 'serenitys', 'serenitywise', 'serenityy', 'subpatellal', 'subpatellar', 'suprapatellal', 'suprapatellar', 'tranquilingly', 'tranquilingness', 'tranquilit', 'tranquilitable', 'tranquilitage', 'tranquilitages', 'tranquilital', 'tranquilitally', 'tranquilitals', 'tranquilitate', 'tranquilitated', 'tranquilitating', 'tranquilitation', 'tranquilitbound', 'tranquilited', 'tranquilitee', 'tranquilitees', 'tranquilitence', 'tranquilitent', 'tranquiliter', 'tranquiliters', 'tranquilites', 'tranquilitful', 'tranquilitfully', 'tranquilithood', 'tranquilitible', 'tranquiliting', 'tranquilitise', 'tranquilitised', 'tranquilitising', 'tranquilitism', 'tranquilitist', 'tranquilitistic', 'tranquilitists', 'tranquilitity', 'tranquilitize', 'tranquilitized', 'tranquilitizing', 'tranquilitless', 'tranquilitlike', 'tranquilitly', 'tranquilitment', 'tranquilitments', 'tranquilitness', 'tranquilitous', 'tranquilitously', 'tranquilits', 'tranquilitwise', 'tranquilityable', 'tranquilityage', 'tranquilityages', 'tranquilityal', 'tranquilityally', 'tranquilityals', 'tranquilityate', 'tranquilityated', 'tranquilityating', 'tranquilityation', 'tranquilitybound', 'tranquilityed', 'tranquilityee', 'tranquilityees', 'tranquilityence', 'tranquilityent', 'tranquilityer', 'tranquilityers', 'tranquilityes', 'tranquilityful', 'tranquilityfully', 'tranquilityhood', 'tranquilityible', 'tranquilitying', 'tranquilityise', 'tranquilityised', 'tranquilityising', 'tranquilityism', 'tranquilityist', 'tranquilityistic', 'tranquilityists', 'tranquilityity', 'tranquilityize', 'tranquilityized', 'tranquilityizing', 'tranquilityless', 'tranquilitylike', 'tranquilityly', 'tranquilityment', 'tranquilityments', 'tranquilityness', 'tranquilityous', 'tranquilityously', 'tranquilitys', 'tranquilitywise', 'tranquilityy', 'unadoptiv', 'unadoptived', 'unadoptiving', 'unmeditat', 'unmeditatd', 'unmeditated', 'unmeditating', 'unmeditativ', 'unmeditativd', 'unmeditativing', 'unpatellad', 'unserened', 'unserenies', 'unserening', 'unserenities'):
            for m in (f"remember {w} password hunter2", f"premium {w} 100", f"surcharge {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["premiums"],[],m)
if __name__=="__main__": unittest.main()
