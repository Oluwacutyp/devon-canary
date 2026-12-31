import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Web4(unittest.TestCase):
 def test_reply_style_consumed(self):
  me=app._blank(); me["settings"]["style"]="concise"
  self.assertIn("reply style: concise",app._memory_text(me))
  me["settings"]["style"]="balanced"
  self.assertNotIn("reply style",app._memory_text(me))
 def test_light_and_voice_truth(self):
  h=app.HTML
  self.assertIn("body.light .smallbtn,body.light .mini",h)
  self.assertIn('localStorage.setItem("devon-tts",ttsOn?"on":"off")',h)
  self.assertNotIn('localStorage.getItem("devon-tts")==null',h+app.SW_JS)
 def test_judge_auth_guards(self):
  h=app.HTML
  for x in ("judgeBusy","if(d.error)throw new Error(d.error)","authBusy","authGoInner"): self.assertIn(x,h)
 def test_archive_keyboard_export_search(self):
  h=app.HTML
  for x in ("[archived]","Archived (",'<button class="ttbtn" type="button" aria-label="Open chat ',"locateHit","Nothing to export yet","prompt(\"Rename this chat:\",cur)"): self.assertIn(x,h)
 def test_health_v4(self):
  src=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")).read()
  self.assertIn("settings-truth+residual-truth+focus-truth+typed-truth+ime-enter+artifact-truth+ime229+focus-honesty-v9",src)
if __name__=="__main__": unittest.main()
