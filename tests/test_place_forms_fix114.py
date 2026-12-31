import os,sys,tempfile,unittest
os.environ.setdefault("DEVON_MOCK","1"); os.environ.setdefault("DEVON_HOME",tempfile.mktemp(suffix=".json"))
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
def T(q): return app.chat(q,tz="Africa/Lagos")["reply"]
BARE=("darwin","hobart","melbourne","santo domingo","vienna","san salvador","santa fe")
class Fix114(unittest.TestCase):
 def test_bare_expanded_forms_ambiguous(self):
  for p in BARE:
   for q in (f"what time is it at {p}",f"current time in {p}",f"local time in {p}",
             f"{p} local time",f"time now in {p}",f"what's time in {p}",
             f"tell me the time in {p}",f"time for {p}",f"{p} clock",f"clock in {p}",
             f"what hour is it in {p}",f"date in {p}",f"{p} date",f"timezone of {p}",
             f"time {p}",f"{p} now",f"now {p}",f"{p} current time",
             f"what is the time in {p}",f"what is the current time in {p}",
             f"current time in {p} now",f"what is current time in {p}"):
    self.assertIn("ambiguous",T(q),q)
 def test_current_local_prefix_place_not_dropped(self):
  self.assertIn("Australia/Sydney",T("current time sydney"))
  self.assertIn("Australia/Sydney",T("local time sydney"))
  self.assertIn("Australia/Hobart",T("current time hobart tasmania"))
  for q in ("current time darwin","local time santo domingo","current time london"):
   self.assertIn("ambiguous",T(q),q)
  self.assertIn("Africa/Lagos",T("current time please"))
  self.assertNotEqual(app.chat("current time complexity",tz="Africa/Lagos")["tool"],"time")
 def test_date_forms_routed(self):
  self.assertIn("Australia/Sydney",T("date sydney"))
  self.assertIn("Australia/Sydney",T("sydney today"))
  self.assertIn("ambiguous",T("date darwin"))
  self.assertIn("ambiguous",T("santo domingo today"))
  self.assertNotEqual(app.chat("date night ideas",tz="Africa/Lagos")["tool"],"time")
 def test_suffix_junk_stripped(self):
  for q in ("sydney local time","sydney clock","sydney date","sydney now",
            "sydney current time","time in sydney now","hobart tasmania clock"):
   r=T(q); self.assertNotIn("don't recognise that place",r,q)
  self.assertIn("Australia/Sydney",T("sydney local time"))
 def test_qualified_dominant_unchanged(self):
  self.assertIn("Australia/Hobart",T("current time in hobart tasmania"))
  self.assertIn("Australia/Sydney",T("what is the time in sydney"))
  self.assertIn("Europe/Rome",T("time in venice"))
  self.assertIn("Africa/Lagos",T("local time"))
if __name__=="__main__": unittest.main()
