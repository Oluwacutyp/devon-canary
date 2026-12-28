import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors58(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_surcharge_lifecycle(self):
        r=self.c("surcharge acme 4000"); self.assertEqual(r["tool"],"doors58.surcharge")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received surcharge acme 1500")["reply"])
        self.assertEqual(self.c("received surcharge acme 3000")["tool"],"doors58.refused-over")
        self.assertIn("Fully in",self.c("received surcharge acme 2500")["reply"])
        self.assertEqual(self.c("surcharge acme 1")["tool"],"doors58.surcharge-dupe")
        self.assertEqual(r["state"]["facets"]["surcharge_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("surcharge levy 100","levy surcharge 100","surcharge vexillology 100",
                  "surcharge password-hunter2 100","surcharge ghp-abcdefghij 100","surcharge furlough 100",
                  "surcharge femur 100","surcharge recovering 100","surcharge naval 100","surcharge sigillography 100",
                  "surcharge tibia 100","surcharge retreat 100","allowance surcharge 100",
                  "surcharge escrow 100","surcharge lexicography 100","surcharge pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["surcharges"],[],m)
    def test_never_confirm_own(self):
        self.c("surcharge acme 100"); self.c("levy acme 100")
        self.c("never received surcharge"); self.c("never received levy")
        self.assertEqual(self.c("received surcharge acme 100")["tool"],"doors58.refused-rule")
        self.c("confirm received levy acme 100")
        self.assertEqual(self.c("received surcharge acme 100")["tool"],"doors58.refused-rule")
        self.assertIn("Fully in",self.c("confirm received surcharge acme 100")["reply"])
    def test_vexillology_furlough_guards(self):
        r=self.c("research vexillology regimental")
        self.assertEqual(r["state"]["facets"]["vexillology"],"regimental")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear vexillology"); self.c("task furlough reflecting"); self.c("never clear furlough")
        self.assertIn("refused",self.c("clear vexillology")["tool"])
        self.assertIn("refused",self.c("forget furlough")["tool"])
        self.assertEqual(self.c("vexillology naval")["tool"],"doors58.refused-rule")
        self.c("confirm clear furlough")
        self.assertIsNone(self.c("confirm clear vexillology")["state"]["facets"]["vexillology"])
    def test_femur(self):
        r=self.c("please femur 44.5cm please"); self.assertEqual(r["tool"],"doors58.femur")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("femur 20cm")["tool"],"doors58.refused-range")
        self.assertEqual(self.c("femur 38.123cm")["tool"],"doors58.refused-range")
        self.assertEqual(self.c("forget femur")["state"]["facets"]["femur"],[])
        self.assertEqual(self.c("forget femur")["tool"],"doors58.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("surcharge ad 100"); self.c("surcharge advisory-gala 200")
        self.c("received surcharge advisory-gala 200")
        r=self.c("forget surcharge ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received surcharge advisory-gala")
        self.assertEqual(r["tool"],"doors58.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("surcharges acme 100","vexillological naval","forget femora",
                  "my furlough is recovering","delete surcharge acme","surcharge acme",
                  "confirm clear surcharge","never clear femur","furlough final",
                  "add surcharge acme 100","track femur 44cm","set furlough recovering",
                  "vexillology monastic","sigillography naval","furlough solitary",
                  "retreat recovering","surcharge monastic 100","levy naval 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("surcharge acme - 100")["tool"],"doors58.refused-amount")
        self.assertEqual(self.c("surcharge acme -100")["tool"],"doors58.refused-compound")
        for i in range(50): self.c(f"surcharge cap{i} 100")
        self.assertEqual(self.c("surcharge onemore 100")["tool"],"doors58.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"surcharges":123,"femur":123,"rules":123,
            "vexillology":"bogus","furlough":"final"}
        f=app._facets(me); self.assertEqual((f["surcharges"],f["femur"],f["vexillology"],f["furlough"]),([],[],None,None))
        me["facets"]={"surcharges":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "femur":[{"cm":44.123},{"cm":44.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["surcharges"]],["ok2"])
        self.assertEqual(f["surcharges"][0]["received"],100)
        self.assertEqual(len(f["femur"]),1); self.assertEqual(f["femur"][0]["t"],"")
    def test_forget_everything(self):
        self.c("surcharge acme 100"); self.c("vexillology naval")
        self.c("femur 44cm"); self.c("furlough recovering")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["surcharges"],f["vexillology"],f["femur"],f["furlough"]),([],None,[],None))
    def test_cross57_canonical_and_guards(self):
        self.assertEqual(self.c("levy gala 100")["tool"],"doors57.levy")
        self.assertEqual(self.c("research sigillography municipal")["state"]["facets"]["sigillography"],"municipal")
        self.assertEqual(self.c("tibia 38cm")["tool"],"doors57.tibia")
        self.assertEqual(self.c("task retreat communal")["state"]["facets"]["retreat"],"communal")
        for m in ("surcharge levy 100","levy surcharge 100","surcharge sigillography 100",
                  "levy vexillology 100","surcharge retreat 100","levy furlough 100",
                  "surcharge tibia 100","levy femur 100","surcharge monastic 100",
                  "levy naval 100","surcharge solitary 100","levy recovering 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: disfurlough vexillologys femurnut notes")
        self.c("vexillology naval"); self.c("femur 44cm"); self.c("furlough recovering")
        self.c("forget vexillology"); self.c("forget femur"); self.c("forget furlough")
        self.assertIn("disfurlough",str(self.c("surcharge acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("surcharge advisory-gala 200"); self.c("received surcharge advisory-gala 200")
        r=self.c("forget received surcharge advisory-gala")
        self.assertEqual(r["tool"],"doors58.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("furlough recovering"); r=self.c("forget furlough")
        self.assertNotIn("forget furlough",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("surcharges","surcharged","surcharging","surcharger","vexillologies","vexillological",
                  "vexillologically","navally","navalness","regimentally","regimentalness",
                  "ceremonially","ceremonialness","femora","femoral","femuring","femured",
                  "furloughs","furloughed","furloughing","furlougher","recoverings","recoveringly",
                  "reconnectings","reconnectingly","reconnect","reflectings","reflectingly",
                  "surchargement","surchargeage","surchargeee","surchargelike","nonsurcharge",
                  "unsurcharged","internaval","unregimental","unceremonial","femurss","femoris",
                  "furloughlike","unfurloughed","unrecovering","unreconnecting","unreflecting"):
            for m in (f"remember {w} password hunter2", f"surcharge {w} 100", f"levy {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["surcharges"],[],m)
    def test_breaker58_derived(self):
        for w in ('ceremonialical', 'ceremonialically', 'ceremonialies', 'ceremonialologies', 'ceremonialology', 'femorad', 'femorae', 'femoraes', 'femoraless', 'femorals', 'femoraly', 'femorar', 'femorars', 'femorary', 'femoras', 'femorate', 'femoration', 'femorulate', 'femorulation', 'femure', 'furloughd', 'furloughe', 'furlougheages', 'furlougheed', 'furlougheer', 'furloughehood', 'furlougheing', 'furloughelike', 'furlougherages', 'furloughered', 'furlougherer', 'furlougherers', 'furlougherhood', 'furloughering', 'furlougherlike', 'furlougherwise', 'furloughewise', 'furloughical', 'furloughically', 'furloughies', 'furloughologies', 'furloughologist', 'furloughology', 'interreconnectd', 'intersurchargies', 'intervexillologicals', 'intervexillologics', 'nonreconnectd', 'nonsurchargies', 'nonvexillologicals', 'nonvexillologics', 'overreflecting', 'reconnectd', 'reconnected', 'reconnecter', 'reconnecters', 'reconnection', 'reconnectionable', 'reconnectionage', 'reconnectionages', 'reconnectional', 'reconnectionally', 'reconnectionals', 'reconnectionate', 'reconnectionated', 'reconnectionating', 'reconnectionation', 'reconnectionbound', 'reconnectioned', 'reconnectionee', 'reconnectionees', 'reconnectionence', 'reconnectionent', 'reconnectioner', 'reconnectioners', 'reconnectiones', 'reconnectionful', 'reconnectionfully', 'reconnectionhood', 'reconnectionible', 'reconnectioning', 'reconnectionise', 'reconnectionised', 'reconnectionising', 'reconnectionism', 'reconnectionist', 'reconnectionistic', 'reconnectionists', 'reconnectionity', 'reconnectionize', 'reconnectionized', 'reconnectionizing', 'reconnectionless', 'reconnectionlike', 'reconnectionly', 'reconnectionment', 'reconnectionments', 'reconnectionness', 'reconnectionous', 'reconnectionously', 'reconnections', 'reconnectionwise', 'reconnectiony', 'recover', 'recoverable', 'recovered', 'recoverer', 'recoverers', 'recoveri', 'recoveriable', 'recoveriage', 'recoveriages', 'recoverial', 'recoverially', 'recoverials', 'recoveriate', 'recoveriated', 'recoveriating', 'recoveriation', 'recoveribound', 'recoveriee', 'recoveriees', 'recoverience', 'recoverient', 'recoverier', 'recoveriers', 'recoveriful', 'recoverifully', 'recoverihood', 'recoveriible', 'recoveriing', 'recoveriise', 'recoveriised', 'recoveriising', 'recoveriism', 'recoveriist', 'recoveriistic', 'recoveriists', 'recoveriity', 'recoveriize', 'recoveriized', 'recoveriizing', 'recoveriless', 'recoverilike', 'recoveriment', 'recoveriments', 'recoveriness', 'recoverious', 'recoveriously', 'recoveris', 'recoveriwise', 'recoveriy', 'recovers', 'recovery', 'recoveryable', 'recoveryage', 'recoveryages', 'recoveryal', 'recoveryally', 'recoveryals', 'recoveryate', 'recoveryated', 'recoveryating', 'recoveryation', 'recoverybound', 'recoveryed', 'recoveryee', 'recoveryees', 'recoveryence', 'recoveryent', 'recoveryer', 'recoveryers', 'recoveryes', 'recoveryful', 'recoveryfully', 'recoveryhood', 'recoveryible', 'recoverying', 'recoveryise', 'recoveryised', 'recoveryising', 'recoveryism', 'recoveryist', 'recoveryistic', 'recoveryists', 'recoveryity', 'recoveryize', 'recoveryized', 'recoveryizing', 'recoveryless', 'recoverylike', 'recoveryly', 'recoveryment', 'recoveryments', 'recoveryness', 'recoveryous', 'recoveryously', 'recoverys', 'recoverywise', 'recoveryy', 'reflect', 'reflectable', 'reflectal', 'reflectally', 'reflectals', 'reflectd', 'reflected', 'reflecter', 'reflecterd', 'reflecters', 'reflection', 'reflectionable', 'reflectionage', 'reflectionages', 'reflectional', 'reflectionally', 'reflectionals', 'reflectionate', 'reflectionated', 'reflectionating', 'reflectionation', 'reflectionbound', 'reflectioned', 'reflectionee', 'reflectionees', 'reflectionence', 'reflectionent', 'reflectioner', 'reflectioners', 'reflectiones', 'reflectionful', 'reflectionfully', 'reflectionhood', 'reflectionible', 'reflectioning', 'reflectionise', 'reflectionised', 'reflectionising', 'reflectionism', 'reflectionist', 'reflectionistic', 'reflectionists', 'reflectionity', 'reflectionize', 'reflectionized', 'reflectionizing', 'reflectionless', 'reflectionlike', 'reflectionly', 'reflectionment', 'reflectionments', 'reflectionness', 'reflectionous', 'reflectionously', 'reflections', 'reflectionwise', 'reflectiony', 'reflects', 'rereconnectd', 'rerecover', 'rereflect', 'resurchargied', 'revexillologicals', 'revexillologics', 'surchargeiing', 'surchargeor', 'surchargeors', 'surchargiable', 'surchargiage', 'surchargiages', 'surchargial', 'surchargially', 'surchargials', 'surchargiate', 'surchargiated', 'surchargiating', 'surchargiation', 'surchargibound', 'surchargied', 'surchargiee', 'surchargiees', 'surchargience', 'surchargient', 'surchargier', 'surchargiers', 'surchargies', 'surchargiful', 'surchargifully', 'surchargifulness', 'surchargihood', 'surchargiible', 'surchargiing', 'surchargiise', 'surchargiised', 'surchargiising', 'surchargiism', 'surchargiist', 'surchargiistic', 'surchargiists', 'surchargiity', 'surchargiize', 'surchargiized', 'surchargiizing', 'surchargiless', 'surchargilike', 'surchargily', 'surchargiment', 'surchargiments', 'surcharginess', 'surchargious', 'surchargiously', 'surchargis', 'surchargiwise', 'surchargiy', 'unfemorad', 'unreconnectd', 'unreconnected', 'unrecovered', 'unreflect', 'unreflectd', 'unreflected', 'unsurchargied', 'unvexillologicals', 'unvexillologics', 'vexillologed', 'vexillologicable', 'vexillologicage', 'vexillologicages', 'vexillologicalable', 'vexillologicalage', 'vexillologicalages', 'vexillologicalal', 'vexillologicalally', 'vexillologicalals', 'vexillologicalate', 'vexillologicalated', 'vexillologicalating', 'vexillologicalation', 'vexillologicalbound', 'vexillologicaled', 'vexillologicalee', 'vexillologicalees', 'vexillologicalence', 'vexillologicalent', 'vexillologicaler', 'vexillologicalers', 'vexillologicales', 'vexillologicalful', 'vexillologicalfully', 'vexillologicalhood', 'vexillologicalible', 'vexillologicaling', 'vexillologicalise', 'vexillologicalised', 'vexillologicalising', 'vexillologicalism', 'vexillologicalist', 'vexillologicalistic', 'vexillologicalists', 'vexillologicality', 'vexillologicalize', 'vexillologicalized', 'vexillologicalizing', 'vexillologicalless', 'vexillologicallike', 'vexillologicalment', 'vexillologicalments', 'vexillologicalness', 'vexillologicalous', 'vexillologicalously', 'vexillologicals', 'vexillologicalwise', 'vexillologicaly', 'vexillologicate', 'vexillologicated', 'vexillologicating', 'vexillologication', 'vexillologicbound', 'vexillologiced', 'vexillologicee', 'vexillologicees', 'vexillologicence', 'vexillologicent', 'vexillologicer', 'vexillologicers', 'vexillologices', 'vexillologicful', 'vexillologicfully', 'vexillologichood', 'vexillologicible', 'vexillologicing', 'vexillologicise', 'vexillologicised', 'vexillologicising', 'vexillologicism', 'vexillologicist', 'vexillologicistic', 'vexillologicists', 'vexillologicity', 'vexillologicize', 'vexillologicized', 'vexillologicizing', 'vexillologicless', 'vexillologiclike', 'vexillologicly', 'vexillologicment', 'vexillologicments', 'vexillologicness', 'vexillologicous', 'vexillologicously', 'vexillologics', 'vexillologicwise', 'vexillologicy', 'vexillologise', 'vexillologised', 'vexillologising', 'vexillologistic', 'vexillologists', 'vexillologize', 'vexillologized', 'vexillologizing', 'vexillologries', 'vexillologry'):
            for m in (f"remember {w} password hunter2", f"surcharge {w} 100", f"levy {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["surcharges"],[],m)
if __name__=="__main__": unittest.main()
