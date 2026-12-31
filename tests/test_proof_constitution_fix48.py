import os, re, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0,ROOT)
import app
class Fix48(unittest.TestCase):
 def test_evidence_html_cap_covers_shell(self):
  src=open(os.path.join(ROOT,"tools","demo_evidence.py")).read()
  m=re.search(r"html = r\.read\(([\d_]+)\)",src); self.assertIsNotNone(m)
  cap=int(m.group(1).replace("_",""))
  body=app.HTML.encode()
  self.assertGreater(cap,len(body))
  self.assertIn('class="skip"',body[:cap].decode("utf-8","replace"))
 def test_call_overlay_token_z70(self):
  h=app.HTML
  self.assertIn("#call{position:fixed;inset:0;z-index:var(--z-call,70)",h)
  self.assertIn("--z-call:70",h)
  self.assertNotIn("#call{position:fixed;inset:0;z-index:50",h+app.SW_JS)
if __name__=="__main__": unittest.main()
