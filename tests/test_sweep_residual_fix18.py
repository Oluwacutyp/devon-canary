import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Fix18(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m,**kw): return app.chat(m,self.sid,**kw)
    def test_home_dir_env_not_directory_file(self):
        self.assertFalse(os.path.isdir(app.HOME_FILE))
        app.save_home(app.load_home()); self.assertTrue(os.path.isfile(app.HOME_FILE))
    def test_forget_everything_purges_all(self):
        self.c("bursary travel 100"); self.c("posture seated")
        self.c("code task: build a parser")
        r=self.c("forget everything about me")
        self.assertEqual(r["state"]["facets"]["bursaries"],[])
        self.assertIsNone(r["state"]["facets"]["posture"])
        self.assertEqual(r["state"]["identity"],{})
        self.assertEqual(r["state"].get("coding",[]),[])
    def test_greeting_thinking_honest(self):
        self.assertIn("No tools or commands ran",self.c("hello")["thinking"])
        self.assertTrue(self.c("time in lagos",tz="Africa/Lagos")["thinking"].strip())
    def test_offline_malformed_raises(self):
        with self.assertRaises(ValueError): app.offline_sync(self.sid,"","hello")
        with self.assertRaises(ValueError): app.offline_sync(self.sid,"",{"a":1})
    def test_abbrev_truth_and_places(self):
        for s,want in (("time in pdt","PDT (UTC-07:00)"),("time in wet","WET (UTC+00:00)"),
                       ("time in chst","CHST (UTC+10:00)"),("time in adt","ADT (UTC-03:00)"),
                       ("time in bendigo","Australia/Melbourne"),
                       ("time in lagos unknownville","unknownville")):
            self.assertIn(want,app.chat(s,tz="Africa/Lagos")["reply"],s)
        self.assertEqual(app._valid_tz("newcastle"),"")
        self.assertEqual(app._valid_tz("cet"),"CET")
    def test_forget_calves_refused(self):
        self.assertIn("refused",self.c("forget calves")["tool"])
if __name__=="__main__": unittest.main()
