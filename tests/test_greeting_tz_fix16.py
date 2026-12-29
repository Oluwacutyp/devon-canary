import os,sys,tempfile,unittest
os.environ.setdefault("DEVON_MOCK","1"); os.environ.setdefault("DEVON_HOME",tempfile.mktemp(suffix=".json"))
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Fix16(unittest.TestCase):
 def test_single_zone_countries_not_ambiguous(self):
  for q,z in [("time in ghana","Africa/Accra"),("time in benin","Africa/Porto-Novo"),
              ("time in congo","Africa/Brazzaville"),("time in nigeria","Africa/Lagos"),
              ("time in kenya","Africa/Nairobi"),("time in egypt","Africa/Cairo")]:
   r=app.chat(q,tz="America/Phoenix")["reply"]; self.assertIn(z,r,q); self.assertNotIn("ambiguous",r,q)
  self.assertEqual(app._valid_tz("ghana"),"Africa/Accra")
  self.assertIn("ambiguous",app.chat("time in pemba",tz="America/Phoenix")["reply"])
 def test_abbrev_truth_not_canonical_city(self):
  for q,z in [("time in pst","PST (UTC-08:00) Pacific"),("time in pyt","UTC-03:00"),
              ("time in aest","AEST (UTC+10:00)"),("time in npt","NPT (UTC+05:45)")]:
   self.assertIn(z,app.chat(q,tz="America/Phoenix")["reply"],q)
  self.assertIn("ambiguous",app.chat("time in ist",tz="America/Phoenix")["reply"])
  self.assertEqual(app._valid_tz("cet"),"CET")
  self.assertEqual(app._valid_tz("PST"),"UTC-08:00")
  self.assertEqual(app._valid_tz("newcastle"),"")
 def test_multi_refusal_segment_kept(self):
  r=app.chat("time in lagos unknownville",tz="Africa/Lagos")["reply"]
  self.assertIn("unknownville",r)
  r=app.chat("time in lamu and wajir",tz="Africa/Lagos")["reply"]
  self.assertEqual(r.count("Africa/Nairobi"),1)
if __name__=="__main__": unittest.main()
