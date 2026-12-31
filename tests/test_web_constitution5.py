import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Web5(unittest.TestCase):
 def test_chat_total_state(self):
  me=app._blank(); st=app._state_of(me,"guest",False)
  self.assertEqual(st["chat_total"],0)
 def test_thread_groups_filtered(self):
  h=app.HTML
  for x in ("No chats match that filter","pin.length","arc.length"): self.assertIn(x,h)
  self.assertNotIn("th.style.display=\"none\"",h+app.SW_JS)
 def test_timeouts_busy(self):
  h=app.HTML
  for x in ("fetchTimeout","AbortController","Account action already running","Judge already running","obBusy"): self.assertIn(x,h)
 def test_export_search_mutation_truth(self):
  h=app.HTML
  for x in ("chat_total","Chat switch still loading","not in the items shown","locateSeq","mutGo"): self.assertIn(x,h)
 def test_breaker_p1s(self):
  h=app.HTML
  for x in ("fetchJsonTimeout","mutGo","paintMut","chatsBusy","refreshState","_judgeOp","String(t.title||\"\")"): self.assertIn(x,h)
 def test_health_v5(self):
  src=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"app.py")).read()
  self.assertIn("residual-truth+focus-truth+typed-truth+ime-enter+artifact-truth+ime229+focus-honesty-v9",src)
if __name__=="__main__": unittest.main()
