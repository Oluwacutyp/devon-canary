import os,sys,tempfile,unittest
os.environ.setdefault("DEVON_MOCK","1"); os.environ.setdefault("DEVON_HOME",tempfile.mktemp(suffix=".json"))
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
def T(q): return app.chat(q,tz="Africa/Lagos")["reply"]
class Fix113(unittest.TestCase):
 def test_ambig_bare_sibling_forms(self):
  for p in ("darwin","hobart","melbourne","santo domingo","vienna","san salvador","santa fe"):
   for q in (f"{p} time",f"time at {p}",f"what's the time in {p}",f"now in {p}",f"time in {p} pls",f"{p} timezone"):
    self.assertIn("ambiguous",T(q),q)
 def test_ambig_pair_multiword(self):
  for q in ("lagos santo domingo time","santo domingo lagos time"):
   self.assertIn("ambiguous",T(q),q)
 def test_qualified_still_resolve(self):
  self.assertIn("Australia/Hobart",T("time in hobart tasmania"))
  self.assertIn("Africa/Lagos",T("time in lagos nigeria africa"))
  self.assertIn("Europe/London",T("time in cambridge, england, uk"))
  self.assertIn("Australia/Sydney",T("sydney time"))
 def test_wrong_qualifier_refused(self):
  for q in ("time in london, fr","time in lagos, nigeria, europe","time in victoria australia bc",
            "time in austin oklahoma","time in london usa","time in lagos nigeria asia",
            "time in toronto usa","time in omdurman south sudan",
            "time in africa tx","time in berlin usa","time in lagos, france","time in sydney europe","time in tokyo europe","time in lagos asia"):
   self.assertIn("don't recognise",T(q),q)
 def test_own_time_forms(self):
  for q in ("time in my zone","mate what's the time"):
   o=app.chat(q,tz="Africa/Lagos")
   self.assertEqual(o["tool"],"time",q); self.assertIn("Africa/Lagos",o["reply"],q)
 def test_multi_utc_offset(self):
  r=T("time in lagos and utc+2"); self.assertIn("Africa/Lagos",r); self.assertIn("UTC+2",r)
  r=T("time in lagos and utc-5"); self.assertIn("UTC-5",r)
 def test_brief_crash_shapes(self):
  self.assertIn("Your brief",app._brief_reply(None,"Africa/Lagos"))
  self.assertIn("2,500 coins",app._brief_reply(
   {"identity":{},"tasks":[],"facts":[],"wallet":{"balance":"2,500"},"reminders":[]},"Africa/Lagos"))
if __name__=="__main__": unittest.main()
