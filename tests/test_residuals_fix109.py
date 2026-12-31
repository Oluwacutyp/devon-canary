import os,sys,tempfile,unittest
os.environ.setdefault("DEVON_MOCK","1")
os.environ.setdefault("DEVON_HOME",tempfile.mktemp(suffix=".json"))
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app, motion
class ResidualsFix109(unittest.TestCase):
 def test_same_zone_multi_place_not_duplicated(self):
  r=app.chat("time in lamu and wajir",tz="Africa/Lagos")["reply"]
  self.assertEqual(r.count("Africa/Nairobi"),1,r)
  r=app.chat("what time is it in Lagos and New York",tz="Africa/Lagos")["reply"]
  self.assertIn("Africa/Lagos",r); self.assertIn("America/New_York",r)
 def test_and_names_cache_populated(self):
  app._AND_NAMES61[0]=None; app._AND_NAMES61[1]=None
  app.chat("what time is it in Lagos and New York",tz="Africa/Lagos")
  fresh=sorted((k for k in app._TIME_CITIES if " and " in k or " & " in k),key=len,reverse=True)
  self.assertEqual(app._AND_NAMES61[1],fresh)
 def test_motion_legit_titles_kept(self):
  for raw in ["Password: A Love Story","Password: The User Guide","token: symbol"]:
   self.assertEqual(motion._clean(raw),raw,raw)
 def test_motion_still_redacts(self):
  for raw,bad in [("password: pure darkness","darkness"),
                  ("token: serenity","serenity"),
                  ("password is to tell the truth feather-like","feather"),
                  ("feather-like works for the password","feather")]:
   self.assertNotIn(bad,motion._clean(raw),raw)
 def test_rendered_page_script_parses(self):
  import re,shutil,subprocess
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
  html=app._html()
  if isinstance(html,tuple): html=html[0]
  js=max(re.findall(r"<script>(.*?)</script>",html,re.S),key=len)
  with tempfile.NamedTemporaryFile("w",suffix=".js",delete=False) as f:
   f.write(js); p=f.name
  r=subprocess.run([node,"--check",p],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr[:500])
if __name__=="__main__":unittest.main()
