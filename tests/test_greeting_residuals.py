import os,sys,tempfile,unittest
os.environ.setdefault("DEVON_MOCK","1"); os.environ.setdefault("DEVON_HOME",tempfile.mktemp(suffix=".json"))
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class GreetingResiduals(unittest.TestCase):
 def test_gmt_label_variants(self):
  for q in ("time in gmt","gmt time","what time is it in gmt","time in gmt pls","pls time in gmt"):
   r=app.chat(q,tz="America/Phoenix")["reply"]; self.assertIn(" GMT.",r,q); self.assertNotIn(" UTC.",r,q)
  self.assertIn(" UTC.",app.chat("time in utc",tz="America/Phoenix")["reply"])
 def test_dominant_and_ambiguous(self):
  self.assertIn("Africa/Brazzaville",app.chat("time in congo",tz="America/Phoenix")["reply"])
  self.assertIn("ambiguous",app.chat("time in alexandria",tz="America/Phoenix")["reply"])  # greeting25 _AMBIG25 supersedes dominant pin (fix21)
  self.assertIn("America/Panama",app.chat("time in panama city",tz="America/Phoenix")["reply"])
  self.assertIn("ambiguous",app.chat("time in newcastle",tz="America/Phoenix")["reply"])
  self.assertEqual(app._valid_tz("newcastle"),"")
 def test_multi_same_zone_names_kept(self):
  r=app.chat("time in lagos abuja",tz="Africa/Lagos")["reply"]
  self.assertIn("abuja",r); self.assertEqual(r.count("Africa/Lagos"),1)
  r=app.chat("time in lagos unknownville",tz="Africa/Lagos")["reply"]
  self.assertIn("unknownville",r)
  r=app.chat("time in accra and kumasi",tz="Africa/Lagos")["reply"]
  self.assertEqual(r.count("Africa/Accra"),1); self.assertIn("kumasi",r)
if __name__=="__main__": unittest.main()
