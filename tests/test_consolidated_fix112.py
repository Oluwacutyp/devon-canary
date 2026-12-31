import os,sys,tempfile,unittest
os.environ.setdefault("DEVON_MOCK","1"); os.environ.setdefault("DEVON_HOME",tempfile.mktemp(suffix=".json"))
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Fix112(unittest.TestCase):
 def test_ambig24_bare_places_ambiguous(self):
  for p in ("darwin","hobart","melbourne","santo domingo","vienna","nelson","london"):
   r=app.chat("time in "+p,tz="Africa/Lagos")["reply"]
   self.assertIn("ambiguous",r,p)
   self.assertEqual(app._valid_tz(p),"",p)
 def test_qualified_forms_still_resolve(self):
  self.assertIn("Australia/Hobart",app.chat("time in hobart tasmania",tz="Africa/Lagos")["reply"])
  self.assertEqual(app._valid_tz("hobart tasmania"),"Australia/Hobart")
  self.assertEqual(app._valid_tz("nelson nz"),"Pacific/Auckland")
 def test_unambiguous_unchanged(self):
  self.assertIn("Australia/Sydney",app.chat("time in sydney",tz="Africa/Lagos")["reply"])
  self.assertIn("Africa/Lagos",app.chat("time in lagos",tz="Africa/Lagos")["reply"])
if __name__=="__main__": unittest.main()
