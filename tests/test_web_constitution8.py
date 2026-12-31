import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Web8(unittest.TestCase):
 def test_ime_enter_composer(self):
  self.assertIn('e.key==="Enter"&&!e.shiftKey&&imeKey(e)){e.preventDefault();return}',app.HTML)
 def test_ime_enter_add_inputs(self):
  for fid in ("newnote","newfact","newjournal","newtask","jcontent","ap"):
   self.assertIn(fid,app.HTML)
  self.assertGreaterEqual(app.HTML.count("!imeKey(e)"),8)
 def test_save_artifact_failure_reenables(self):
  self.assertIn('toast("Save failed: "',app.HTML);self.assertIn("sv.disabled=false;",app.HTML)
 def test_artifact_actions_busy_error(self):
  for x in ("artGo","Rename needs a title","data-artpin"): self.assertIn(x,app.HTML)
 def test_artifact_rename_prefill_trim(self):
  self.assertIn('prompt("Rename artifact:",cur)',app.HTML)
  self.assertIn("title:nt",app.HTML)
 def test_keepob_dead_removed(self):
  self.assertNotIn("keepOb",app.HTML+app.SW_JS)
 def test_sels_dead_removed(self):
  self.assertNotIn("selS",app.HTML+app.SW_JS)
 def test_focusr_no_steal(self):
  self.assertIn('aeR===document.body&&!setPtr?focusS:""',app.HTML)
 def test_typed_draft_preserved(self):
  self.assertIn("My draft: ",app.HTML)
  self.assertIn("ex.includes(hv)",app.HTML)
 def test_health_v8(self):
  src=open(os.path.join(os.path.dirname(os.path.dirname(
      os.path.abspath(__file__))))+"/app.py").read()
  self.assertIn("artifact-truth+ime229+focus-honesty-v9",src)
if __name__=="__main__": unittest.main()
