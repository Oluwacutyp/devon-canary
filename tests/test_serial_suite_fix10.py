import os,sys,tempfile,unittest,json
os.environ.setdefault("DEVON_MOCK","1");os.environ.setdefault("DEVON_HOME",tempfile.mktemp(suffix=".json"))
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app,avatar
class Fix10(unittest.TestCase):
 def test_tz_ambig_and_continent_tail(self):
  self.assertEqual(app._valid_tz("new south wales"),"")
  self.assertEqual(app._valid_tz("lagos, nigeria, africa"),"Africa/Lagos")
  self.assertEqual(app._valid_tz("lagos nigeria africa"),"Africa/Lagos")
  self.assertIn("ambiguous",app.chat("time in new south wales",tz="America/Phoenix")["reply"])
 def test_avatar_queue_and_rig(self):
  q=avatar.audience_queue([{"user":"a","text":"hi!","priority":1},{"user":"a","text":"hi!"},{"user":"b","text":"password: hunter2 https://spam.example","priority":9},{"user":"a","text":"again"},{"user":"a","text":"third"}],limit=5)
  self.assertEqual(q["queue"][0]["user"],"a")
  self.assertNotIn("hunter2",json.dumps(q))
  with self.assertRaises(ValueError):
   avatar.rig_plan("secret-garden-rose.png",list(avatar.PARTS),100,100)
 def test_web35_node_via_file(self):
  src=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"tests","test_web_constitution35.py")).read()
  self.assertNotIn('node,"-e",js',src)
if __name__=="__main__":unittest.main()
