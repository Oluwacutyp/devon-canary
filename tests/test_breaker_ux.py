import os,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1";os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class BreakerUX(unittest.TestCase):
 def test_busy_taps_queue_not_vanish(self):
  h=app.HTML
  for x in ("sendQueue","— Devon will run it next","const x=_queueShift();if(x)send(x,true)",
            "Type a message first","Draft cleared.","Composer already empty."):
   self.assertIn(x,h)
  self.assertNotIn("if(!msg||inflight)return",h+app.SW_JS)
 def test_github_link_tap_target(self):
  self.assertIn('padding:12px 4px">Code on GitHub',app.HTML)
if __name__=="__main__":unittest.main()
