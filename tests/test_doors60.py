import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors60(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_emolument_lifecycle(self):
        r=self.c("emolument acme 4000"); self.assertEqual(r["tool"],"doors60.emolument")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received emolument acme 1500")["reply"])
        self.assertEqual(self.c("received emolument acme 3000")["tool"],"doors60.refused-over")
        self.assertIn("Fully in",self.c("received emolument acme 2500")["reply"])
        self.assertEqual(self.c("emolument acme 1")["tool"],"doors60.emolument-dupe")
        self.assertEqual(r["state"]["facets"]["emolument_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("emolument premium 100","premium emolument 100","emolument palaeography 100",
                  "emolument password-hunter2 100","emolument ghp-abcdefghij 100","emolument interlude 100",
                  "emolument coccyx 100","emolument playful 100","emolument uncial 100","emolument genealogy 100",
                  "emolument patella 100","emolument respite 100","allowance emolument 100",
                  "emolument escrow 100","emolument lexicography 100","emolument pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["emoluments"],[],m)
    def test_never_confirm_own(self):
        self.c("emolument acme 100"); self.c("premium acme 100")
        self.c("never received emolument"); self.c("never received premium")
        self.assertEqual(self.c("received emolument acme 100")["tool"],"doors60.refused-rule")
        self.c("confirm received premium acme 100")
        self.assertEqual(self.c("received emolument acme 100")["tool"],"doors60.refused-rule")
        self.assertIn("Fully in",self.c("confirm received emolument acme 100")["reply"])
    def test_palaeography_interlude_guards(self):
        r=self.c("research palaeography caroline")
        self.assertEqual(r["state"]["facets"]["palaeography"],"caroline")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear palaeography"); self.c("task interlude contemplative"); self.c("never clear interlude")
        self.assertIn("refused",self.c("clear palaeography")["tool"])
        self.assertIn("refused",self.c("forget interlude")["tool"])
        self.assertEqual(self.c("palaeography uncial")["tool"],"doors60.refused-rule")
        self.c("confirm clear interlude")
        self.assertIsNone(self.c("confirm clear palaeography")["state"]["facets"]["palaeography"])
    def test_coccyx(self):
        r=self.c("please coccyx 4.5cm please"); self.assertEqual(r["tool"],"doors60.coccyx")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("coccyx 20cm")["tool"],"doors60.refused-range")
        self.assertEqual(self.c("coccyx 4.123cm")["tool"],"doors60.refused-range")
        self.assertEqual(self.c("forget coccyx")["state"]["facets"]["coccyx"],[])
        self.assertEqual(self.c("forget coccyx")["tool"],"doors60.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("emolument ad 100"); self.c("emolument advisory-gala 200")
        self.c("received emolument advisory-gala 200")
        r=self.c("forget emolument ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received emolument advisory-gala")
        self.assertEqual(r["tool"],"doors60.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("emoluments acme 100","palaeographical uncial","forget coccyges",
                  "my interlude is playful","delete emolument acme","emolument acme",
                  "confirm clear emolument","never clear coccyx","interlude final",
                  "add emolument acme 100","track coccyx 5cm","set interlude playful",
                  "palaeography maternal","genealogy uncial","interlude serene",
                  "respite playful","emolument maternal 100","premium uncial 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("emolument acme - 100")["tool"],"doors60.refused-amount")
        self.assertEqual(self.c("emolument acme -100")["tool"],"doors60.refused-compound")
        for i in range(50): self.c(f"emolument cap{i} 100")
        self.assertEqual(self.c("emolument onemore 100")["tool"],"doors60.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"emoluments":123,"coccyx":123,"rules":123,
            "palaeography":"bogus","interlude":"final"}
        f=app._facets(me); self.assertEqual((f["emoluments"],f["coccyx"],f["palaeography"],f["interlude"]),([],[],None,None))
        me["facets"]={"emoluments":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "coccyx":[{"cm":4.123},{"cm":4.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["emoluments"]],["ok2"])
        self.assertEqual(f["emoluments"][0]["received"],100)
        self.assertEqual(len(f["coccyx"]),1); self.assertEqual(f["coccyx"][0]["t"],"")
    def test_forget_everything(self):
        self.c("emolument acme 100"); self.c("palaeography uncial")
        self.c("coccyx 5cm"); self.c("interlude playful")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["emoluments"],f["palaeography"],f["coccyx"],f["interlude"]),([],None,[],None))
    def test_cross59_canonical_and_guards(self):
        self.assertEqual(self.c("premium gala 100")["tool"],"doors59.premium")
        self.assertEqual(self.c("research genealogy paternal")["state"]["facets"]["genealogy"],"paternal")
        self.assertEqual(self.c("patella 5cm")["tool"],"doors59.patella")
        self.assertEqual(self.c("task respite meditative")["state"]["facets"]["respite"],"meditative")
        for m in ("emolument premium 100","premium emolument 100","emolument genealogy 100",
                  "premium palaeography 100","emolument respite 100","premium interlude 100",
                  "emolument patella 100","premium coccyx 100","emolument maternal 100",
                  "premium uncial 100","emolument serene 100","premium playful 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disinterlude palaeographys coccyxnut notes")
        self.c("palaeography uncial"); self.c("coccyx 5cm"); self.c("interlude playful")
        self.c("forget palaeography"); self.c("forget coccyx"); self.c("forget interlude")
        self.assertIn("disinterlude",str(self.c("emolument acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("emolument advisory-gala 200"); self.c("received emolument advisory-gala 200")
        r=self.c("forget received emolument advisory-gala")
        self.assertEqual(r["tool"],"doors60.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("interlude playful"); r=self.c("forget interlude")
        self.assertNotIn("forget interlude",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("emoluments","emolumentd","emolumenting","emolumentr","genealogies","palaeographical",
                  "palaeographically","uncially","uncialness","carolinely","carolineness",
                  "gothicly","gothicness","coccyges","coccygeal","coccyxing","coccygeals",
                  "interludes","interludeed","interludeing","interludeer","playfuls","playfully",
                  "mindfuls","mindfully","mindful","contemplatives","contemplatively",
                  "emolumentment","emolumentage","emolumentee","emolumentlike","nonemolument",
                  "unemolumentd","interuncial","uncaroline","ungothic","coccyxss","coccygeally",
                  "interludelike","uninterludeed","unplayful","unmindful","uncontemplative"):
            for m in (f"remember {w} password hunter2", f"emolument {w} 100", f"premium {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["emoluments"],[],m)
    def test_breaker60_derived(self):
        for w in ('carolin', 'carolinies', 'coccya', 'coccyae', 'coccyal', 'coccyally', 'coccyals', 'coccyance', 'coccyant', 'coccyar', 'coccyars', 'coccyary', 'coccyate', 'coccyation', 'coccygealess', 'coccygeally', 'coccygealy', 'coccygesd', 'coccygese', 'coccygeses', 'coccygesless', 'coccygeslike', 'coccygesly', 'coccygesry', 'coccygess', 'coccyi', 'coccyulate', 'coccyulation', 'coccyus', 'coccyxaless', 'coccyxaly', 'coccyxd', 'contemplat', 'contemplatable', 'contemplatal', 'contemplatally', 'contemplatals', 'contemplataround', 'contemplatd', 'contemplater', 'contemplaterd', 'contemplaters', 'contemplatingly', 'contemplatingness', 'contemplationable', 'contemplationage', 'contemplationages', 'contemplational', 'contemplationally', 'contemplationals', 'contemplationate', 'contemplationated', 'contemplationating', 'contemplationation', 'contemplationbound', 'contemplationed', 'contemplationee', 'contemplationees', 'contemplationence', 'contemplationent', 'contemplationer', 'contemplationers', 'contemplationes', 'contemplationful', 'contemplationfully', 'contemplationhood', 'contemplationible', 'contemplationing', 'contemplationise', 'contemplationised', 'contemplationising', 'contemplationism', 'contemplationist', 'contemplationistic', 'contemplationists', 'contemplationity', 'contemplationize', 'contemplationized', 'contemplationizing', 'contemplationless', 'contemplationlike', 'contemplationly', 'contemplationment', 'contemplationments', 'contemplationness', 'contemplationous', 'contemplationously', 'contemplationwise', 'contemplationy', 'contemplativ', 'contemplativaround', 'contemplativd', 'contemplativeerd', 'contemplativeion', 'contemplativeionable', 'contemplativeionage', 'contemplativeionages', 'contemplativeional', 'contemplativeionally', 'contemplativeionals', 'contemplativeionate', 'contemplativeionated', 'contemplativeionating', 'contemplativeionation', 'contemplativeionbound', 'contemplativeioned', 'contemplativeionee', 'contemplativeionees', 'contemplativeionence', 'contemplativeionent', 'contemplativeioner', 'contemplativeioners', 'contemplativeiones', 'contemplativeionful', 'contemplativeionfully', 'contemplativeionhood', 'contemplativeionible', 'contemplativeioning', 'contemplativeionise', 'contemplativeionised', 'contemplativeionising', 'contemplativeionism', 'contemplativeionist', 'contemplativeionistic', 'contemplativeionists', 'contemplativeionity', 'contemplativeionize', 'contemplativeionized', 'contemplativeionizing', 'contemplativeionless', 'contemplativeionlike', 'contemplativeionly', 'contemplativeionment', 'contemplativeionments', 'contemplativeionness', 'contemplativeionous', 'contemplativeionously', 'contemplativeions', 'contemplativeionwise', 'contemplativeiony', 'contemplativingly', 'contemplativingness', 'contemplativover', 'contemplatover', 'contemplats', 'downcontemplat', 'downcontemplativ', 'emolumente', 'emolumentiable', 'emolumentiage', 'emolumentiages', 'emolumential', 'emolumentially', 'emolumentials', 'emolumentiate', 'emolumentiated', 'emolumentiating', 'emolumentiation', 'emolumentibound', 'emolumentied', 'emolumentiee', 'emolumentiees', 'emolumentience', 'emolumentient', 'emolumentier', 'emolumentiers', 'emolumenties', 'emolumentiful', 'emolumentifully', 'emolumentifulness', 'emolumentihood', 'emolumentiible', 'emolumentiing', 'emolumentiise', 'emolumentiised', 'emolumentiising', 'emolumentiism', 'emolumentiist', 'emolumentiistic', 'emolumentiists', 'emolumentiity', 'emolumentiize', 'emolumentiized', 'emolumentiizing', 'emolumentiless', 'emolumentilike', 'emolumentily', 'emolumentiment', 'emolumentiments', 'emolumentiness', 'emolumentious', 'emolumentiously', 'emolumentis', 'emolumentiwise', 'emolumentiy', 'emolumentor', 'emolumentors', 'gothicd', 'gothice', 'gothiceed', 'gothiceing', 'gothicical', 'gothicically', 'gothicies', 'gothicologies', 'gothicologist', 'gothicology', 'infracoccygeal', 'infracoccyxal', 'intercarolin', 'intercontemplating', 'intercontemplativing', 'interemolumenties', 'interludeeages', 'interludeeed', 'interludeeer', 'interludeehood', 'interludeeing', 'interludeelike', 'interludeerages', 'interludeered', 'interludeerer', 'interludeerers', 'interludeerhood', 'interludeering', 'interludeerlike', 'interludeerwise', 'interludeewise', 'interludeical', 'interludeically', 'interludeies', 'interludeologies', 'interludeologist', 'interludeology', 'interluderages', 'interludered', 'interluderer', 'interluderers', 'interluderhood', 'interludering', 'interluderlike', 'interluderwise', 'intermindfuld', 'intermindfuling', 'interpalaeographicals', 'interpalaeographics', 'interplayfuling', 'mindfuld', 'mindfulingly', 'mindfulingness', 'mindfulion', 'mindfulionable', 'mindfulionage', 'mindfulionages', 'mindfulional', 'mindfulionally', 'mindfulionals', 'mindfulionate', 'mindfulionated', 'mindfulionating', 'mindfulionation', 'mindfulionbound', 'mindfulioned', 'mindfulionee', 'mindfulionees', 'mindfulionence', 'mindfulionent', 'mindfulioner', 'mindfulioners', 'mindfuliones', 'mindfulionful', 'mindfulionfully', 'mindfulionhood', 'mindfulionible', 'mindfulioning', 'mindfulionise', 'mindfulionised', 'mindfulionising', 'mindfulionism', 'mindfulionist', 'mindfulionistic', 'mindfulionists', 'mindfulionity', 'mindfulionize', 'mindfulionized', 'mindfulionizing', 'mindfulionless', 'mindfulionlike', 'mindfulionly', 'mindfulionment', 'mindfulionments', 'mindfulionness', 'mindfulionous', 'mindfulionously', 'mindfulions', 'mindfulionwise', 'mindfuliony', 'mindfulit', 'mindfulitable', 'mindfulitage', 'mindfulitages', 'mindfulital', 'mindfulitally', 'mindfulitals', 'mindfulitate', 'mindfulitated', 'mindfulitating', 'mindfulitation', 'mindfulitbound', 'mindfulited', 'mindfulitee', 'mindfulitees', 'mindfulitence', 'mindfulitent', 'mindfuliter', 'mindfuliters', 'mindfulites', 'mindfulitful', 'mindfulitfully', 'mindfulithood', 'mindfulitible', 'mindfuliting', 'mindfulitise', 'mindfulitised', 'mindfulitising', 'mindfulitism', 'mindfulitist', 'mindfulitistic', 'mindfulitists', 'mindfulitity', 'mindfulitize', 'mindfulitized', 'mindfulitizing', 'mindfulitless', 'mindfulitlike', 'mindfulitly', 'mindfulitment', 'mindfulitments', 'mindfulitness', 'mindfulitous', 'mindfulitously', 'mindfulits', 'mindfulitwise', 'mindfulnessable', 'mindfulnessage', 'mindfulnessages', 'mindfulnessal', 'mindfulnessally', 'mindfulnessals', 'mindfulnessate', 'mindfulnessated', 'mindfulnessating', 'mindfulnessation', 'mindfulnessbound', 'mindfulnessed', 'mindfulnessee', 'mindfulnessees', 'mindfulnessence', 'mindfulnessent', 'mindfulnesser', 'mindfulnessers', 'mindfulnesses', 'mindfulnessful', 'mindfulnessfully', 'mindfulnesshood', 'mindfulnessible', 'mindfulnessing', 'mindfulnessise', 'mindfulnessised', 'mindfulnessising', 'mindfulnessism', 'mindfulnessist', 'mindfulnessistic', 'mindfulnessists', 'mindfulnessity', 'mindfulnessize', 'mindfulnessized', 'mindfulnessizing', 'mindfulnessless', 'mindfulnesslike', 'mindfulnessly', 'mindfulnessment', 'mindfulnessments', 'mindfulnessness', 'mindfulnessous', 'mindfulnessously', 'mindfulnesss', 'mindfulnesswise', 'mindfulnessy', 'noncarolin', 'noncontemplating', 'noncontemplativing', 'nonemolumenties', 'nonmindfuld', 'nonmindfuling', 'nonpalaeographicals', 'nonpalaeographics', 'nonplayfuling', 'overcontemplating', 'overcontemplative', 'overcontemplativing', 'palaeographed', 'palaeographicable', 'palaeographicage', 'palaeographicages', 'palaeographicalable', 'palaeographicalage', 'palaeographicalages', 'palaeographicalal', 'palaeographicalally', 'palaeographicalals', 'palaeographicalate', 'palaeographicalated', 'palaeographicalating', 'palaeographicalation', 'palaeographicalbound', 'palaeographicaled', 'palaeographicalee', 'palaeographicalees', 'palaeographicalence', 'palaeographicalent', 'palaeographicaler', 'palaeographicalers', 'palaeographicales', 'palaeographicalful', 'palaeographicalfully', 'palaeographicalhood', 'palaeographicalible', 'palaeographicaling', 'palaeographicalise', 'palaeographicalised', 'palaeographicalising', 'palaeographicalism', 'palaeographicalist', 'palaeographicalistic', 'palaeographicalists', 'palaeographicality', 'palaeographicalize', 'palaeographicalized', 'palaeographicalizing', 'palaeographicalless', 'palaeographicallike', 'palaeographicalment', 'palaeographicalments', 'palaeographicalness', 'palaeographicalous', 'palaeographicalously', 'palaeographicals', 'palaeographicalwise', 'palaeographicaly', 'palaeographicate', 'palaeographicated', 'palaeographicating', 'palaeographication', 'palaeographicbound', 'palaeographiced', 'palaeographicee', 'palaeographicees', 'palaeographicence', 'palaeographicent', 'palaeographicer', 'palaeographicers', 'palaeographices', 'palaeographicful', 'palaeographicfully', 'palaeographichood', 'palaeographicible', 'palaeographicing', 'palaeographicise', 'palaeographicised', 'palaeographicising', 'palaeographicism', 'palaeographicist', 'palaeographicistic', 'palaeographicists', 'palaeographicity', 'palaeographicize', 'palaeographicized', 'palaeographicizing', 'palaeographicless', 'palaeographiclike', 'palaeographicly', 'palaeographicment', 'palaeographicments', 'palaeographicness', 'palaeographicous', 'palaeographicously', 'palaeographics', 'palaeographicwise', 'palaeographicy', 'palaeographing', 'palaeographise', 'palaeographised', 'palaeographising', 'palaeographism', 'palaeographistic', 'palaeographists', 'palaeographize', 'palaeographized', 'palaeographizing', 'palaeographology', 'palaeographries', 'palaeographry', 'playfuld', 'playfule', 'playfuleed', 'playfuleing', 'playfuli', 'playfuliable', 'playfuliage', 'playfuliages', 'playfulial', 'playfulially', 'playfulials', 'playfuliate', 'playfuliated', 'playfuliating', 'playfuliation', 'playfulibound', 'playfuliee', 'playfuliees', 'playfulience', 'playfulient', 'playfulier', 'playfuliers', 'playfuliful', 'playfulifully', 'playfulihood', 'playfuliible', 'playfuliing', 'playfuliise', 'playfuliised', 'playfuliising', 'playfuliism', 'playfuliist', 'playfuliistic', 'playfuliists', 'playfuliity', 'playfuliize', 'playfuliized', 'playfuliizing', 'playfuliless', 'playfulilike', 'playfuliment', 'playfuliments', 'playfuliness', 'playfulingly', 'playfulingness', 'playfulious', 'playfuliously', 'playfulis', 'playfuliti', 'playfulitiable', 'playfulitiage', 'playfulitiages', 'playfulitial', 'playfulitially', 'playfulitials', 'playfulitiate', 'playfulitiated', 'playfulitiating', 'playfulitiation', 'playfulitibound', 'playfulitied', 'playfulitiee', 'playfulitiees', 'playfulitience', 'playfulitient', 'playfulitier', 'playfulitiers', 'playfulities', 'playfulitiful', 'playfulitifully', 'playfulitihood', 'playfulitiible', 'playfulitiing', 'playfulitiise', 'playfulitiised', 'playfulitiising', 'playfulitiism', 'playfulitiist', 'playfulitiistic', 'playfulitiists', 'playfulitiity', 'playfulitiize', 'playfulitiized', 'playfulitiizing', 'playfulitiless', 'playfulitilike', 'playfulitily', 'playfulitiment', 'playfulitiments', 'playfulitiness', 'playfulitious', 'playfulitiously', 'playfulitis', 'playfulitiwise', 'playfulitiy', 'playfuliwise', 'playfuliy', 'playfulnessable', 'playfulnessage', 'playfulnessages', 'playfulnessal', 'playfulnessally', 'playfulnessals', 'playfulnessate', 'playfulnessated', 'playfulnessating', 'playfulnessation', 'playfulnessbound', 'playfulnessed', 'playfulnessee', 'playfulnessees', 'playfulnessence', 'playfulnessent', 'playfulnesser', 'playfulnessers', 'playfulnesses', 'playfulnessful', 'playfulnessfully', 'playfulnesshood', 'playfulnessible', 'playfulnessing', 'playfulnessise', 'playfulnessised', 'playfulnessising', 'playfulnessism', 'playfulnessist', 'playfulnessistic', 'playfulnessists', 'playfulnessity', 'playfulnessize', 'playfulnessized', 'playfulnessizing', 'playfulnessless', 'playfulnesslike', 'playfulnessly', 'playfulnessment', 'playfulnessments', 'playfulnessness', 'playfulnessous', 'playfulnessously', 'playfulnesss', 'playfulnesswise', 'playfulnessy', 'playfulyable', 'playfulyage', 'playfulyages', 'playfulyal', 'playfulyally', 'playfulyals', 'playfulyate', 'playfulyated', 'playfulyating', 'playfulyation', 'playfulybound', 'playfulyed', 'playfulyee', 'playfulyees', 'playfulyence', 'playfulyent', 'playfulyer', 'playfulyers', 'playfulyes', 'playfulyful', 'playfulyfully', 'playfulyhood', 'playfulyible', 'playfulying', 'playfulyise', 'playfulyised', 'playfulyising', 'playfulyism', 'playfulyist', 'playfulyistic', 'playfulyists', 'playfulyity', 'playfulyize', 'playfulyized', 'playfulyizing', 'playfulyless', 'playfulylike', 'playfulyly', 'playfulyment', 'playfulyments', 'playfulyness', 'playfulyous', 'playfulyously', 'playfulys', 'playfulywise', 'playfulyy', 'recarolin', 'recarolining', 'recontemplat', 'recontemplating', 'recontemplativ', 'recontemplativing', 'reemolumentied', 'regothiceing', 'remindfuld', 'repalaeographicals', 'repalaeographics', 'replayfuleing', 'subcoccygeal', 'subcoccyxal', 'supracoccygeal', 'supracoccyxal', 'uncarolin', 'uncarolined', 'uncarolining', 'uncoccygesd', 'uncoccyxd', 'uncontemplat', 'uncontemplatd', 'uncontemplated', 'uncontemplating', 'uncontemplativ', 'uncontemplativd', 'uncontemplatived', 'uncontemplativing', 'unemolumentied', 'ungothicd', 'ungothiceed', 'ungothiceing', 'unmindfuld', 'unpalaeographicals', 'unpalaeographics', 'unplayfuld', 'unplayfuleed', 'unplayfuleing', 'unplayfulities'):
            for m in (f"remember {w} password hunter2", f"emolument {w} 100", f"premium {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["emoluments"],[],m)
if __name__=="__main__": unittest.main()
