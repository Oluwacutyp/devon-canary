import os,sys,tempfile,unittest
os.environ.setdefault("DEVON_MOCK","1");os.environ.setdefault("DEVON_HOME",tempfile.mktemp(suffix=".json"))
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class ContinentTail(unittest.TestCase):
 def test_matching_continent_tail_resolves(self):
  for q,want in (("lagos, nigeria, africa","Africa/Lagos"),
   ("lagos nigeria africa","Africa/Lagos"),("lagos africa","Africa/Lagos"),
   ("nairobi kenya africa","Africa/Nairobi"),("accra ghana africa","Africa/Accra"),
   ("tokyo japan asia","Asia/Tokyo"),("paris france europe","Europe/Paris"),
   ("london uk europe","Europe/London"),("sydney australia oceania","Australia/Sydney"),
   ("auckland oceania","Pacific/Auckland"),("new york north america","America/New_York"),
   ("honolulu, north america","Pacific/Honolulu"),("paris texas north america","America/Chicago"),
   ("sao paulo south america","America/Sao_Paulo"),("lima peru south america","America/Lima"),
   ("lagos portugal europe","Europe/Lisbon"),("seychelles africa","Indian/Mahe"),
   ("male asia","Indian/Maldives"),("reykjavik europe","Atlantic/Reykjavik"),
   ("cape town south africa","Africa/Johannesburg"),("south africa","Africa/Johannesburg")):
   self.assertEqual(app._valid_tz(q),want,q)
 def test_wrong_continent_tail_refused(self):
  for q in ("lagos europe","lagos asia","lagos portugal africa","tokyo europe",
   "paris africa","paris texas europe","sydney europe","new york south america",
   "sao paulo north america","bermuda europe","galapagos oceania","moscow asia"):
   self.assertEqual(app._valid_tz(q),"",q)
 def test_bare_region_still_refused(self):
  for q in ("africa","asia","europe","oceania","north america","south america",
   "central america","latin america","west africa","southeast asia",
   "eastern europe","new south wales"):
   self.assertEqual(app._valid_tz(q),"",q)
if __name__=="__main__":unittest.main()
