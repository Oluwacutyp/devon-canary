import os,sys,tempfile,unittest,re,shutil,subprocess,json
os.environ.setdefault("DEVON_MOCK","1");os.environ.setdefault("DEVON_HOME",tempfile.mktemp(suffix=".json"))
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));sys.path.insert(0,ROOT)
SRC=open(os.path.join(ROOT,"app.py")).read()
class Fix17(unittest.TestCase):
 def test_page_script_parses(self):
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
  import app as _app
  _html=_app._html(); _html=_html[0] if isinstance(_html,tuple) else _html
  js=max(re.findall(r"<script>(.*?)</script>",_html,re.S),key=len)  # fix109: rendered page, not source splice artifact
  with tempfile.NamedTemporaryFile("w",suffix=".js",delete=False) as f:f.write(js);p=f.name
  r=subprocess.run([node,"--check",p],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr[:500])
 def test_snapshots_no_drift(self):
  import app,avatar,glassfx
  self.assertEqual(app._AVATAR_STATUS_SNAPSHOT["version"],avatar.VERSION)
  self.assertTrue(app._ORGAN_STATUS_SNAPSHOTS["glassfx"].startswith(glassfx.VERSION))
 def test_greet_lazy(self):
  self.assertIsNone(__import__("app")._GREET_RE._compiled if hasattr(__import__("app")._GREET_RE,"_compiled") else "compiled")
 def test_avatar_queue_user_kept(self):
  import avatar
  q=avatar.audience_queue([{"user":"a","text":"hi!","priority":1},{"user":"b","text":"password: hunter2","priority":9}],limit=5)
  self.assertEqual(q["queue"][0]["user"],"a");self.assertNotIn("hunter2",json.dumps(q))
if __name__=="__main__":unittest.main()
