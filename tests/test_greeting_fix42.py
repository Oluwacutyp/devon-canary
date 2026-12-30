import os,sys,tempfile,unittest
os.environ.setdefault("DEVON_MOCK","1"); os.environ.setdefault("DEVON_HOME",tempfile.mktemp(suffix=".json"))
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Fix42(unittest.TestCase):
 def test_unknown_segment_kept_with_and(self):
  r=app.chat("time in lagos and unknownville",tz="Africa/Lagos")["reply"]
  self.assertIn("unknownville",r); self.assertIn("don't recognise",r)
  r=app.chat("time in lagos unknownville",tz="Africa/Lagos")["reply"]
  self.assertIn("unknownville",r); self.assertIn("don't recognise",r)
  r=app.chat("time in lagos abuja",tz="Africa/Lagos")["reply"]
  self.assertIn("abuja",r); self.assertEqual(r.count("Africa/Lagos"),1)
  r=app.chat("time in trinidad and tobago and lagos",tz="America/Phoenix")["reply"]
  self.assertIn("America/Port_of_Spain",r); self.assertNotIn("don't recognise",r)
 def test_nicosia_canonical_asia(self):
  self.assertEqual(app._valid_tz("nicosia"),"Asia/Nicosia")
  self.assertIn("Asia/Nicosia",app.chat("time in nicosia",tz="Africa/Lagos")["reply"])
 def test_facts_explicit_name_and_base(self):
  self.assertEqual(app._facts17({"facts":[{"text":"name anu"}]}).get("name"),"anu")
  self.assertEqual(app._facts17({"facts":[{"text":"my base is exeter"}]}).get("timezone"),"Europe/London")
 def test_newer_spec_ambiguity_pins(self):
  # greeting30/32/36 ambig sets + greeting39/40 cordoba dominant are newer
  # spec than greeting9/10/17 + breaker23 pins (fix42 stale-pin refresh).
  for s in ("time in wellington","time in syracuse","time in exeter"):
   self.assertIn("ambiguous",app.chat(s,tz="Africa/Lagos")["reply"],s)
  self.assertIn("America/Argentina/Cordoba",app.chat("time in cordoba",tz="America/Phoenix")["reply"])
  self.assertEqual(app._valid_tz("wellington nz"),"Pacific/Auckland")
  self.assertEqual(app._valid_tz("exeter england"),"Europe/London")
  self.assertEqual(app._valid_tz("cordoba spain"),"Europe/Madrid")
if __name__=="__main__": unittest.main()
