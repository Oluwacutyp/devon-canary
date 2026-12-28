import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Doors61(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_payout_lifecycle(self):
        r=self.c("payout acme 4000"); self.assertEqual(r["tool"],"doors61.payout")
        self.assertIn("not cash",r["reply"])
        self.assertIn("partial",self.c("received payout acme 1500")["reply"])
        self.assertEqual(self.c("received payout acme 3000")["tool"],"doors61.refused-over")
        self.assertIn("Fully in",self.c("received payout acme 2500")["reply"])
        self.assertEqual(self.c("payout acme 1")["tool"],"doors61.payout-dupe")
        self.assertEqual(r["state"]["facets"]["payout_expected_total"],4000)
    def test_reserved_secret(self):
        for m in ("payout emolument 100","emolument payout 100","payout epigraphy 100",
                  "payout password-hunter2 100","payout ghp-abcdefghij 100","payout hiatus 100",
                  "payout metacarpal 100","payout dreamy 100","payout hieratic 100","payout palaeography 100",
                  "payout coccyx 100","payout interlude 100","allowance payout 100",
                  "payout escrow 100","payout lexicography 100","payout pilgrimage 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
            self.assertEqual(r["state"]["facets"]["payouts"],[],m)
    def test_never_confirm_own(self):
        self.c("payout acme 100"); self.c("emolument acme 100")
        self.c("never received payout"); self.c("never received emolument")
        self.assertEqual(self.c("received payout acme 100")["tool"],"doors61.refused-rule")
        self.c("confirm received emolument acme 100")
        self.assertEqual(self.c("received payout acme 100")["tool"],"doors61.refused-rule")
        self.assertIn("Fully in",self.c("confirm received payout acme 100")["reply"])
    def test_epigraphy_hiatus_guards(self):
        r=self.c("research epigraphy demotic")
        self.assertEqual(r["state"]["facets"]["epigraphy"],"demotic")
        self.assertIn("not a verified source",r["reply"])
        self.c("never clear epigraphy"); self.c("task hiatus bucolic"); self.c("never clear hiatus")
        self.assertIn("refused",self.c("clear epigraphy")["tool"])
        self.assertIn("refused",self.c("forget hiatus")["tool"])
        self.assertEqual(self.c("epigraphy hieratic")["tool"],"doors61.refused-rule")
        self.c("confirm clear hiatus")
        self.assertIsNone(self.c("confirm clear epigraphy")["state"]["facets"]["epigraphy"])
    def test_metacarpal(self):
        r=self.c("please metacarpal 7.5cm please"); self.assertEqual(r["tool"],"doors61.metacarpal")
        self.assertIn("not a diagnosis",r["reply"])
        self.assertEqual(self.c("metacarpal 20cm")["tool"],"doors61.refused-range")
        self.assertEqual(self.c("metacarpal 7.123cm")["tool"],"doors61.refused-range")
        self.assertEqual(self.c("forget metacarpal")["state"]["facets"]["metacarpal"],[])
        self.assertEqual(self.c("forget metacarpal")["tool"],"doors61.forget-miss")
    def test_forget_purge_scoped(self):
        self.c("payout ad 100"); self.c("payout advisory-gala 200")
        self.c("received payout advisory-gala 200")
        r=self.c("forget payout ad")
        self.assertIn("advisory",str(r["state"]["chat"]))
        r=self.c("forget received payout advisory-gala")
        self.assertEqual(r["tool"],"doors61.forget")
        self.assertNotIn("advisory",str(r["state"]["chats"]))
    def test_compound_plural(self):
        for m in ("payouts acme 100","palaeographical hieratic","forget coccyges",
                  "my hiatus is dreamy","delete payout acme","payout acme",
                  "confirm clear payout","never clear metacarpal","hiatus final",
                  "add payout acme 100","track metacarpal 5cm","set hiatus dreamy",
                  "epigraphy uncial","palaeography hieratic","hiatus playful",
                  "interlude dreamy","payout uncial 100","emolument hieratic 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_cap_negative(self):
        self.assertEqual(self.c("payout acme - 100")["tool"],"doors61.refused-amount")
        self.assertEqual(self.c("payout acme -100")["tool"],"doors61.refused-compound")
        for i in range(50): self.c(f"payout cap{i} 100")
        self.assertEqual(self.c("payout onemore 100")["tool"],"doors61.refused-cap")
    def test_sanitize(self):
        me=app._blank(); me["facets"]={"payouts":123,"metacarpal":123,"rules":123,
            "epigraphy":"bogus","hiatus":"final"}
        f=app._facets(me); self.assertEqual((f["payouts"],f["metacarpal"],f["epigraphy"],f["hiatus"]),([],[],None,None))
        me["facets"]={"payouts":[{"label":"api key is hunter2","amount":100},
            {"label":"ok2","amount":100,"received":500},{"label":"huge","amount":10**400}],
            "metacarpal":[{"cm":7.123},{"cm":7.5,"t":"secret is hunter2"}]}
        f=app._facets(me)
        self.assertEqual([r["label"] for r in f["payouts"]],["ok2"])
        self.assertEqual(f["payouts"][0]["received"],100)
        self.assertEqual(len(f["metacarpal"]),1); self.assertEqual(f["metacarpal"][0]["t"],"")
    def test_forget_everything(self):
        self.c("payout acme 100"); self.c("epigraphy hieratic")
        self.c("metacarpal 5cm"); self.c("hiatus dreamy")
        r=self.c("please forget everything about me!")
        f=r["state"]["facets"]
        self.assertEqual((f["payouts"],f["epigraphy"],f["metacarpal"],f["hiatus"]),([],None,[],None))
    def test_cross60_canonical_and_guards(self):
        self.assertEqual(self.c("emolument gala 100")["tool"],"doors60.emolument")
        self.assertEqual(self.c("research palaeography caroline")["state"]["facets"]["palaeography"],"caroline")
        self.assertEqual(self.c("coccyx 4cm")["tool"],"doors60.coccyx")
        self.assertEqual(self.c("task interlude contemplative")["state"]["facets"]["interlude"],"contemplative")
        for m in ("payout emolument 100","emolument payout 100","payout palaeography 100",
                  "emolument epigraphy 100","payout interlude 100","emolument hiatus 100",
                  "payout coccyx 100","emolument metacarpal 100","payout uncial 100",
                  "emolument hieratic 100","payout playful 100","emolument dreamy 100"):
            r=self.c(m); self.assertIn("refused",r["tool"],m)
        self.c("journal: dishiatus epigraphys metacarpalnut notes")
        self.c("epigraphy hieratic"); self.c("metacarpal 5cm"); self.c("hiatus dreamy")
        self.c("forget epigraphy"); self.c("forget metacarpal"); self.c("forget hiatus")
        self.assertIn("dishiatus",str(self.c("payout acme 1")["state"]["chat"]))
    def test_forget_turn_redacted(self):
        self.c("payout advisory-gala 200"); self.c("received payout advisory-gala 200")
        r=self.c("forget received payout advisory-gala")
        self.assertEqual(r["tool"],"doors61.forget")
        self.assertNotIn("advisory",str(r["state"]["chat"]))
        self.assertNotIn("advisory",str(r["state"]["chats"]))
        self.c("hiatus dreamy"); r=self.c("forget hiatus")
        self.assertNotIn("forget hiatus",str(r["state"]["chats"]))
    def test_derived_guarded(self):
        for w in ("payouts","payoutd","payouting","payoutr","genealogies","palaeographical",
                  "palaeographically","hieraticly","hieraticness","demoticly","demoticness",
                  "cuneiformly","cuneiformness","coccyges","coccygeal","metacarpaling","coccygeals",
                  "hiatuss","hiatused","hiatusing","hiatuser","dreamys","dreamyly",
                  "idyllics","idyllicly","idyllic","bucolics","bucolicly",
                  "payoutment","payoutage","payoutee","payoutlike","nonpayout",
                  "unpayoutd","interhieratic","undemotic","uncuneiform","metacarpalss","coccygeally",
                  "hiatuslike","unhiatused","undreamy","unidyllic","unbucolic"):
            for m in (f"remember {w} password hunter2", f"payout {w} 100", f"emolument {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["payouts"],[],m)
    def test_breaker61_derived(self):
        for w in ('bucolicaround', 'bucolicd', 'bucolice', 'bucoliceed', 'bucoliceing', 'bucolicerd', 'bucolicingly', 'bucolicingness', 'bucolicion', 'bucolicionable', 'bucolicionage', 'bucolicionages', 'bucolicional', 'bucolicionally', 'bucolicionals', 'bucolicionate', 'bucolicionated', 'bucolicionating', 'bucolicionation', 'bucolicionbound', 'bucolicioned', 'bucolicionee', 'bucolicionees', 'bucolicionence', 'bucolicionent', 'bucolicioner', 'bucolicioners', 'bucoliciones', 'bucolicionful', 'bucolicionfully', 'bucolicionhood', 'bucolicionible', 'bucolicioning', 'bucolicionise', 'bucolicionised', 'bucolicionising', 'bucolicionism', 'bucolicionist', 'bucolicionistic', 'bucolicionists', 'bucolicionity', 'bucolicionize', 'bucolicionized', 'bucolicionizing', 'bucolicionless', 'bucolicionlike', 'bucolicionly', 'bucolicionment', 'bucolicionments', 'bucolicionness', 'bucolicionous', 'bucolicionously', 'bucolicions', 'bucolicionwise', 'bucoliciony', 'bucolicive', 'bucolicively', 'bucoliciveness', 'bucolicor', 'bucolicover', 'cuneiformd', 'cuneiforme', 'cuneiformeed', 'cuneiformeing', 'cuneiformical', 'cuneiformically', 'cuneiformies', 'cuneiformologies', 'cuneiformologist', 'cuneiformology', 'demoticd', 'demotice', 'demoticeed', 'demoticeing', 'demoticies', 'downbucolic', 'dreami', 'dreaminessable', 'dreaminessage', 'dreaminessages', 'dreaminessal', 'dreaminessally', 'dreaminessals', 'dreaminessate', 'dreaminessated', 'dreaminessating', 'dreaminessation', 'dreaminessbound', 'dreaminessed', 'dreaminessee', 'dreaminessees', 'dreaminessence', 'dreaminessent', 'dreaminesser', 'dreaminessers', 'dreaminesses', 'dreaminessful', 'dreaminessfully', 'dreaminesshood', 'dreaminessible', 'dreaminessing', 'dreaminessise', 'dreaminessised', 'dreaminessising', 'dreaminessism', 'dreaminessist', 'dreaminessistic', 'dreaminessists', 'dreaminessity', 'dreaminessize', 'dreaminessized', 'dreaminessizing', 'dreaminessless', 'dreaminesslike', 'dreaminessly', 'dreaminessment', 'dreaminessments', 'dreaminessness', 'dreaminessous', 'dreaminessously', 'dreaminesss', 'dreaminesswise', 'dreaminessy', 'dreamyd', 'dreamye', 'dreamyeed', 'dreamyeing', 'dreamyi', 'dreamyiable', 'dreamyiage', 'dreamyiages', 'dreamyial', 'dreamyially', 'dreamyials', 'dreamyiate', 'dreamyiated', 'dreamyiating', 'dreamyiation', 'dreamyibound', 'dreamyiee', 'dreamyiees', 'dreamyience', 'dreamyient', 'dreamyier', 'dreamyiers', 'dreamyiful', 'dreamyifully', 'dreamyihood', 'dreamyiible', 'dreamyiing', 'dreamyiise', 'dreamyiised', 'dreamyiising', 'dreamyiism', 'dreamyiist', 'dreamyiistic', 'dreamyiists', 'dreamyiity', 'dreamyiize', 'dreamyiized', 'dreamyiizing', 'dreamyiless', 'dreamyilike', 'dreamyiment', 'dreamyiments', 'dreamyiness', 'dreamyingly', 'dreamyingness', 'dreamyious', 'dreamyiously', 'dreamyis', 'dreamyiti', 'dreamyitiable', 'dreamyitiage', 'dreamyitiages', 'dreamyitial', 'dreamyitially', 'dreamyitials', 'dreamyitiate', 'dreamyitiated', 'dreamyitiating', 'dreamyitiation', 'dreamyitibound', 'dreamyitied', 'dreamyitiee', 'dreamyitiees', 'dreamyitience', 'dreamyitient', 'dreamyitier', 'dreamyitiers', 'dreamyities', 'dreamyitiful', 'dreamyitifully', 'dreamyitihood', 'dreamyitiible', 'dreamyitiing', 'dreamyitiise', 'dreamyitiised', 'dreamyitiising', 'dreamyitiism', 'dreamyitiist', 'dreamyitiistic', 'dreamyitiists', 'dreamyitiity', 'dreamyitiize', 'dreamyitiized', 'dreamyitiizing', 'dreamyitiless', 'dreamyitilike', 'dreamyitily', 'dreamyitiment', 'dreamyitiments', 'dreamyitiness', 'dreamyitious', 'dreamyitiously', 'dreamyitis', 'dreamyitiwise', 'dreamyitiy', 'dreamyiwise', 'dreamyiy', 'dreamynesses', 'dreamyyable', 'dreamyyage', 'dreamyyages', 'dreamyyal', 'dreamyyally', 'dreamyyals', 'dreamyyate', 'dreamyyated', 'dreamyyating', 'dreamyyation', 'dreamyybound', 'dreamyyed', 'dreamyyee', 'dreamyyees', 'dreamyyence', 'dreamyyent', 'dreamyyer', 'dreamyyers', 'dreamyyes', 'dreamyyful', 'dreamyyfully', 'dreamyyhood', 'dreamyyible', 'dreamyying', 'dreamyyise', 'dreamyyised', 'dreamyyising', 'dreamyyism', 'dreamyyist', 'dreamyyistic', 'dreamyyists', 'dreamyyity', 'dreamyyize', 'dreamyyized', 'dreamyyizing', 'dreamyyless', 'dreamyylike', 'dreamyyly', 'dreamyyment', 'dreamyyments', 'dreamyyness', 'dreamyyous', 'dreamyyously', 'dreamyys', 'dreamyywise', 'dreamyyy', 'epigraphed', 'epigraphicable', 'epigraphicage', 'epigraphicages', 'epigraphicalable', 'epigraphicalage', 'epigraphicalages', 'epigraphicalal', 'epigraphicalally', 'epigraphicalals', 'epigraphicalate', 'epigraphicalated', 'epigraphicalating', 'epigraphicalation', 'epigraphicalbound', 'epigraphicaled', 'epigraphicalee', 'epigraphicalees', 'epigraphicalence', 'epigraphicalent', 'epigraphicaler', 'epigraphicalers', 'epigraphicales', 'epigraphicalful', 'epigraphicalfully', 'epigraphicalhood', 'epigraphicalible', 'epigraphicaling', 'epigraphicalise', 'epigraphicalised', 'epigraphicalising', 'epigraphicalism', 'epigraphicalist', 'epigraphicalistic', 'epigraphicalists', 'epigraphicality', 'epigraphicalize', 'epigraphicalized', 'epigraphicalizing', 'epigraphicalless', 'epigraphicallike', 'epigraphicalment', 'epigraphicalments', 'epigraphicalness', 'epigraphicalous', 'epigraphicalously', 'epigraphicals', 'epigraphicalwise', 'epigraphicaly', 'epigraphicate', 'epigraphicated', 'epigraphicating', 'epigraphication', 'epigraphicbound', 'epigraphiced', 'epigraphicee', 'epigraphicees', 'epigraphicence', 'epigraphicent', 'epigraphicer', 'epigraphicers', 'epigraphices', 'epigraphicful', 'epigraphicfully', 'epigraphichood', 'epigraphicible', 'epigraphicing', 'epigraphicise', 'epigraphicised', 'epigraphicising', 'epigraphicism', 'epigraphicist', 'epigraphicistic', 'epigraphicists', 'epigraphicity', 'epigraphicize', 'epigraphicized', 'epigraphicizing', 'epigraphicless', 'epigraphiclike', 'epigraphicly', 'epigraphicment', 'epigraphicments', 'epigraphicness', 'epigraphicous', 'epigraphicously', 'epigraphics', 'epigraphicwise', 'epigraphicy', 'epigraphing', 'epigraphise', 'epigraphised', 'epigraphising', 'epigraphism', 'epigraphistic', 'epigraphists', 'epigraphize', 'epigraphized', 'epigraphizing', 'epigraphology', 'epigraphries', 'epigraphry', 'hiatusd', 'hiatuse', 'hiatuseages', 'hiatuseed', 'hiatuseer', 'hiatuseerages', 'hiatuseered', 'hiatuseerer', 'hiatuseerers', 'hiatuseerhood', 'hiatuseering', 'hiatuseerlike', 'hiatuseers', 'hiatuseerwise', 'hiatusehood', 'hiatuseing', 'hiatuselike', 'hiatuserages', 'hiatusered', 'hiatuserer', 'hiatuserers', 'hiatuserhood', 'hiatusering', 'hiatuserlike', 'hiatuserwise', 'hiatusewise', 'hiatusical', 'hiatusically', 'hiatusies', 'hiatusologies', 'hiatusologist', 'hiatusology', 'idyllicd', 'idyllicingly', 'idyllicingness', 'idyllicion', 'idyllicionable', 'idyllicionage', 'idyllicionages', 'idyllicional', 'idyllicionally', 'idyllicionals', 'idyllicionate', 'idyllicionated', 'idyllicionating', 'idyllicionation', 'idyllicionbound', 'idyllicioned', 'idyllicionee', 'idyllicionees', 'idyllicionence', 'idyllicionent', 'idyllicioner', 'idyllicioners', 'idylliciones', 'idyllicionful', 'idyllicionfully', 'idyllicionhood', 'idyllicionible', 'idyllicioning', 'idyllicionise', 'idyllicionised', 'idyllicionising', 'idyllicionism', 'idyllicionist', 'idyllicionistic', 'idyllicionists', 'idyllicionity', 'idyllicionize', 'idyllicionized', 'idyllicionizing', 'idyllicionless', 'idyllicionlike', 'idyllicionly', 'idyllicionment', 'idyllicionments', 'idyllicionness', 'idyllicionous', 'idyllicionously', 'idyllicions', 'idyllicionwise', 'idylliciony', 'idyllicit', 'idyllicitable', 'idyllicitage', 'idyllicitages', 'idyllicital', 'idyllicitally', 'idyllicitals', 'idyllicitate', 'idyllicitated', 'idyllicitating', 'idyllicitation', 'idyllicitbound', 'idyllicited', 'idyllicitee', 'idyllicitees', 'idyllicitence', 'idyllicitent', 'idylliciter', 'idylliciters', 'idyllicites', 'idyllicitful', 'idyllicitfully', 'idyllicithood', 'idyllicitible', 'idylliciting', 'idyllicitise', 'idyllicitised', 'idyllicitising', 'idyllicitism', 'idyllicitist', 'idyllicitistic', 'idyllicitists', 'idyllicitity', 'idyllicitize', 'idyllicitized', 'idyllicitizing', 'idyllicitless', 'idyllicitlike', 'idyllicitly', 'idyllicitment', 'idyllicitments', 'idyllicitness', 'idyllicitous', 'idyllicitously', 'idyllicits', 'idyllicitwise', 'idyllicnessable', 'idyllicnessage', 'idyllicnessages', 'idyllicnessal', 'idyllicnessally', 'idyllicnessals', 'idyllicnessate', 'idyllicnessated', 'idyllicnessating', 'idyllicnessation', 'idyllicnessbound', 'idyllicnessed', 'idyllicnessee', 'idyllicnessees', 'idyllicnessence', 'idyllicnessent', 'idyllicnesser', 'idyllicnessers', 'idyllicnesses', 'idyllicnessful', 'idyllicnessfully', 'idyllicnesshood', 'idyllicnessible', 'idyllicnessing', 'idyllicnessise', 'idyllicnessised', 'idyllicnessising', 'idyllicnessism', 'idyllicnessist', 'idyllicnessistic', 'idyllicnessists', 'idyllicnessity', 'idyllicnessize', 'idyllicnessized', 'idyllicnessizing', 'idyllicnessless', 'idyllicnesslike', 'idyllicnessly', 'idyllicnessment', 'idyllicnessments', 'idyllicnessness', 'idyllicnessous', 'idyllicnessously', 'idyllicnesss', 'idyllicnesswise', 'idyllicnessy', 'inframetacarpal', 'inframetacarpalal', 'interbucolicing', 'interdreamying', 'interepigraphicals', 'interepigraphics', 'interidyllicd', 'interidyllicing', 'interpayouties', 'metacarpa', 'metacarpae', 'metacarpalaless', 'metacarpalaly', 'metacarpald', 'metacarpaless', 'metacarpalsd', 'metacarpalse', 'metacarpalses', 'metacarpalsless', 'metacarpalslike', 'metacarpalsly', 'metacarpalsry', 'metacarpance', 'metacarpant', 'metacarpar', 'metacarpars', 'metacarpary', 'metacarpate', 'metacarpation', 'metacarpi', 'metacarpid', 'metacarpie', 'metacarpies', 'metacarpiless', 'metacarpilike', 'metacarpily', 'metacarpiry', 'metacarpis', 'metacarpulate', 'metacarpulation', 'metacarpus', 'nonbucolicing', 'nondreamying', 'nonepigraphicals', 'nonepigraphics', 'nonidyllicd', 'nonidyllicing', 'nonpayouties', 'overbucolic', 'overbucolicing', 'payoutary', 'payoute', 'payoutiable', 'payoutiage', 'payoutiages', 'payoutial', 'payoutially', 'payoutials', 'payoutiate', 'payoutiated', 'payoutiating', 'payoutiation', 'payoutibound', 'payoutied', 'payoutiee', 'payoutiees', 'payoutience', 'payoutient', 'payoutier', 'payoutiers', 'payouties', 'payoutiful', 'payoutifully', 'payoutifulness', 'payoutihood', 'payoutiible', 'payoutiing', 'payoutiise', 'payoutiised', 'payoutiising', 'payoutiism', 'payoutiist', 'payoutiistic', 'payoutiists', 'payoutiity', 'payoutiize', 'payoutiized', 'payoutiizing', 'payoutiless', 'payoutilike', 'payoutily', 'payoutiment', 'payoutiments', 'payoutiness', 'payoutious', 'payoutiously', 'payoutis', 'payoutiwise', 'payoutiy', 'payoutor', 'payoutors', 'rebucoliceing', 'recuneiformeing', 'redemoticeing', 'redreamyeing', 'reepigraphicals', 'reepigraphics', 'reidyllicd', 'repayoutied', 'submetacarpal', 'submetacarpalal', 'suprametacarpal', 'suprametacarpalal', 'unbucolicd', 'unbucoliceed', 'unbucoliceing', 'uncuneiformd', 'uncuneiformeed', 'uncuneiformeing', 'undemoticd', 'undemoticeed', 'undemoticeing', 'undreamies', 'undreamyd', 'undreamyeed', 'undreamyeing', 'undreamyities', 'unepigraphicals', 'unepigraphics', 'unidyllicd', 'unmetacarpald', 'unmetacarpalsd', 'unmetacarpid', 'unpayoutied'):
            for m in (f"remember {w} password hunter2", f"payout {w} 100", f"emolument {w} 100"):
                r=self.c(m); self.assertIn("refused",r["tool"],m)
                self.assertNotIn("hunter2",r["reply"],m)
                self.assertEqual(r["state"]["facets"]["payouts"],[],m)
if __name__=="__main__": unittest.main()
