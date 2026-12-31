import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Web7(unittest.TestCase):
 def test_threadsearch_persistent(self):
  h=app.HTML
  for x in ('id="threadlist"','id="threadhead"',"lastThreads=threads",
            "renderThreads(lastThreads)"): self.assertIn(x,h)
  # input is created once, not per keystroke render
  self.assertEqual(h.count('id="threadsearch"'),1)
 def test_onboard_touched_guard(self):
  h=app.HTML
  for x in ("obTouched","obFree"): self.assertIn(x,h)
 def test_settings_detect_touched_guard(self):
  h=app.HTML
  for x in ("setTouched","setFree","Detect kept the fields"): self.assertIn(x,h)
 def test_settings_focus_at_resolve(self):
  h=app.HTML
  for x in ("focusR","selR","aeR"): self.assertIn(x,h)
 def test_hit_focus_and_keys(self):
  h=app.HTML
  for x in ("paintHits","keepKey","hitKeys","ArrowDown","ArrowUp"): self.assertIn(x,h)
 def test_artifact_hit_locates(self):
  h=app.HTML
  self.assertEqual(h.count("renderArtifacts(lastState);locateHit(h.title)"),2)
 def test_locate_focuses(self):
  h=app.HTML
  for x in ('querySelector("summary")','setAttribute("tabindex","-1")',
            "preventScroll:true"): self.assertIn(x,h)
 def test_no_detect_overwrite_typed_city(self):
  h=app.HTML
  self.assertNotIn('if(x.city)document.getElementById("ob-city")',h+app.SW_JS)
  self.assertNotIn('if(x.city)document.getElementById("set-city")',h+app.SW_JS)
 def test_breaker_p2s(self):
  h=app.HTML
  for x in ("countryClash","obClash","detectSeq","saveBody","keepKey",
            "e.isComposing","startScene","_obDetect","lastThreadAccount",
            'el.dataset.dirty="1";\n    dm.textContent=countryClash'):
   self.assertIn(x,h)
  self.assertNotIn("delete el.dataset.dirty;\n    if(notify",h+app.SW_JS)
 def test_health_v8(self):
  src=open(os.path.join(os.path.dirname(os.path.dirname(
      os.path.abspath(__file__))),"app.py")).read()
  self.assertIn("artifact-truth+ime229+focus-honesty-v9",src)
if __name__=="__main__": unittest.main()
