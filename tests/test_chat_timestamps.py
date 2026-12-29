import os,sys,tempfile,pathlib,re,unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
h=pathlib.Path(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"app.py")).read_text()
class Timestamps(unittest.TestCase):
 def test_greeting_no_clock(self):
  r=app._greeting_reply({"identity":{},"tasks":[],"facts":[]},"Africa/Lagos")
  self.assertNotIn("Africa/Lagos",r); self.assertNotIn("UTC",r)
  self.assertIsNone(re.search(r"\b\d{1,2}:\d{2}\b",r),r)
  self.assertIsNone(re.search(r"\b(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b",r),r)
 def test_brief_locale_anchor(self):
  # greeting carries no clock; brief is the locale anchor and names tz (fix7)
  r=app._brief_reply({"identity":{},"tasks":[],"facts":[],"wallet":{"balance":0}},"Africa/Lagos")
  self.assertIn("Africa/Lagos",r)
 def test_whatsapp_timestamps(self):
  for marker in ("msgtime","daydiv","datepill","stampMsg","dayLabel"):
   self.assertIn(marker,h)
  self.assertIn('"ts":int(_now().timestamp()*1000)',h)
  self.assertIn("c.ts||c.t",h)
if __name__=="__main__": unittest.main()
