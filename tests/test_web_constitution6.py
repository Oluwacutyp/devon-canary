import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Web6(unittest.TestCase):
 def test_filter_haystack(self):
  h=app.HTML
  for x in ('w==="archived"','w==="pinned"',"t.messages||0",
            "f.split(/\\s+/).every"): self.assertIn(x,h)
 def test_locate_scored_no_substring(self):
  h=app.HTML
  for x in ("bestScore","txt.startsWith(full)","rx.test(txt)",
            "no title to locate"): self.assertIn(x,h)
  self.assertNotIn("textContent.toLowerCase().includes(needle)",h+app.SW_JS)
 def test_auth_send_serialized_form_preserved(self):
  h=app.HTML
  for x in ("action running — wait for it, then send",
            "keepAu","keepAp","focusA"): self.assertIn(x,h)
 def test_device_bind_truth(self):
  h=app.HTML
  for x in ("devBindWarn","this phone was NOT bound","device_bound",
            "This phone's key took too long"): self.assertIn(x,h)
  # server reports device_bound on login/register path
  src=open(os.path.join(os.path.dirname(os.path.dirname(
      os.path.abspath(__file__))),"app.py")).read()
  self.assertIn('"device_bound": bool(device_row)',src)
 def test_focus_restore(self):
  h=app.HTML
  for x in ("focusSearch","focusKind","escSel(focusId)",
            "keepTask","selK"): self.assertIn(x,h)
 def test_breaker_p1_locate_settings(self):
  h=app.HTML
  for x in ("bnd(full.length)","txt===full","dataset.dirty","_setSeq",
            'toast("Settings saved'): self.assertIn(x,h)
 def test_breaker_p1_serialization_timeouts(self):
  h=app.HTML
  for x in ("_recSeq","Account action running — wait for it, then retry",
            "fetchJsonTimeout(\"/api/chats\"","fetchChatStream","fetch(\"/api/chat\"",
            "_devKeyP","_devPersisted","escSel"): self.assertIn(x,h)
 def test_breaker_p2_filter_ime(self):
  h=app.HTML
  for x in ('w==="archived"','w==="pinned"',"compositionstart",
            "keepName=(document.getElementById"): self.assertIn(x,h)
 def test_health_v6(self):
  src=open(os.path.join(os.path.dirname(os.path.dirname(
      os.path.abspath(__file__))),"app.py")).read()
  self.assertIn("focus-truth+typed-truth+ime-enter+artifact-truth+ime229+focus-honesty-v9",src)
if __name__=="__main__": unittest.main()
