import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Web3(unittest.TestCase):
 def test_search_race_guard(self):
  h=app.HTML; self.assertIn("searchSeq",h); self.assertIn("if(seq!==searchSeq)return",h)
  self.assertIn('if(!query){document.getElementById("searchhits").innerHTML="";return}',h)
  self.assertIn("Search failed:",h)
 def test_attach_reset_and_error(self):
  h=app.HTML; self.assertIn('e.target.value="";if(!f)return',h); self.assertIn("Attach failed:",h)
 def test_quick_add_clear_on_success_busy(self):
  h=app.HTML; self.assertGreaterEqual(h.count("dataset.busy"),8)
  self.assertIn("if(el.value.trim()===v)el.value=",h)
 def test_health_v3(self):
  src=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"app.py")).read()
  self.assertIn("control-races+settings-truth+residual-truth+focus-truth+typed-truth+ime-enter+artifact-truth+ime229+focus-honesty-v9",src)
 def test_call_overlay_above_fullscreen_effective(self):
  h=app.HTML; self.assertNotIn("#call{position:fixed;inset:0;z-index:50",h+app.SW_JS)
  # stale pin refreshed fix48: design-token z-stack, effective z still 70
  self.assertIn("#call{position:fixed;inset:0;z-index:var(--z-call,70)",h)
  self.assertIn("--z-call:70",h)
 def test_delete_offsets_and_inflight_guards(self):
  h=app.HTML
  for x in ("notes_offset","reminders_offset","renderDevices(force)","_devSeq",
            'if(inflight){toast("Wait for Devon'): self.assertIn(x,h)
  me=app._blank(); me["notes"]=[{"text":str(i),"t":""} for i in range(25)]
  me["reminders"]=[{"text":str(i)} for i in range(8)]
  st=app._state_of(me,"guest",False)
  self.assertEqual((st["notes_offset"],st["reminders_offset"]),(5,3))
  self.assertEqual(st["notes"][-1]["text"],"24")
if __name__=="__main__": unittest.main()
