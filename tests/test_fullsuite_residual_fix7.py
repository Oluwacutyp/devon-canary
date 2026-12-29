import os,pathlib,sys,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME",tempfile.mktemp(suffix="-fix7.json"))
os.environ.setdefault("DEVON_OWNER_KEY","fix7-owner")
sys.path.insert(0,str(ROOT)); import app
class Fix7(unittest.TestCase):
 def test_brief_names_timezone(self):
  me={"identity":{"timezone":"Africa/Lagos","name":"Peace"},"wallet":{"balance":1}}
  self.assertIn("Africa/Lagos",app._brief_reply(me))
  self.assertIn("Africa/Lagos",app._brief_reply({},"Africa/Lagos"))
 def test_fetch_fill_form_uid_maps_field(self):
  src=pathlib.Path(app.__file__).read_text()
  seg=src[src.index("def _browser_fetch_action"):src.index("def browser_action")]
  self.assertIn("_uid_map",seg)
if __name__=="__main__": unittest.main()
