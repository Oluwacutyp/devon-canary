import os,sys,unittest
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"]="/tmp/teamcheck-home.json"
import app
class Seams(unittest.TestCase):
 def test_door_prefixes_classify(self):
  self.assertEqual(app.classify_door("health: study plan"),"health")
  self.assertEqual(app.classify_door("create: write a poem about rain"),"create")
 def test_door_gate_source(self):
  src=open(app.__file__).read()
  self.assertIn("create studio|create:",src)
 def test_fact_recall(self):
  sid="seam-test-1"
  r1=app.chat("remember my walk code is mango42",sid)
  r=app.chat("what is my walk code?",r1["state"]["session"])
  self.assertIn("mango42",r["reply"]);self.assertEqual(r["tool"],"memory.recall")
if __name__=="__main__":unittest.main()
