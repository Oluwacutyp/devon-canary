import os,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1";os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Fix15(unittest.TestCase):
 def setUp(self):
  if os.path.exists(app.HOME_FILE):os.remove(app.HOME_FILE)
 def test_coding_and_design_doors_live(self):
  r=app.chat("code task: build a python cli that renames photos by date, no dependencies, tests first")
  self.assertEqual(r["tool"],"coding.artifact");self.assertIn("Nothing was executed",r["reply"])
  sid=r["state"]["session"]
  d=app.chat("design brief: landing page for a bakery, blue accent, mobile first",sid)
  self.assertEqual(d["tool"],"design.spec");self.assertIn("No image was generated",d["reply"])
  self.assertEqual(app.chat("run my coding artifact",sid)["tool"],"coding.refused-execution")
  self.assertEqual(app.chat("generate a logo image for a bakery",sid)["tool"],"design.refused-image")
if __name__=="__main__":unittest.main()
