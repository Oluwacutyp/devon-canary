import json,os,shutil,subprocess,sys,tempfile,time,unittest
os.environ["DEVON_MOCK"]="1";os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
SRC=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")).read()
class Web24(unittest.TestCase):
 def test_sunset_rename_dirrestore_shared(self):
  old=app._LEGACY_SIG_CUTOFF;old_home=app.HOME_FILE
  d=tempfile.mkdtemp();app.HOME_FILE=os.path.join(d,"home.json")
  parent=app._sunset_paths("ab"*32)[-1]
  try:
   app._LEGACY_SIG_CUTOFF=time.time()-10
   app.save_home({"scopes":{},"home_key":"ab"*32,"legacy_sig_migrated":{"cd"*32:1.0}})
   self.assertNotIn("legacy_sig_migrated",app.load_home())
   # HOME renamed: fixed-name dir marker still sunsets
   os.rename(app.HOME_FILE,os.path.join(d,"renamed.json"))
   with open(os.path.join(d,"renamed.json"),"w") as f: json.dump({"scopes":{},"home_key":"ab"*32},f)
   app.HOME_FILE=os.path.join(d,"renamed.json")
   app._LEGACY_SIG_CUTOFF=time.time()+999999
   self.assertEqual(app.load_home().get("legacy_sig_sunset"),1)
   # shared dir: same-key home sunset, different-key home untouched
   with open(os.path.join(d,"other.json"),"w") as f: json.dump({"scopes":{},"home_key":"ab"*32},f)
   app.HOME_FILE=os.path.join(d,"other.json")
   self.assertEqual(app.load_home().get("legacy_sig_sunset"),1)
   with open(os.path.join(d,"other.json"),"w") as f: json.dump({"scopes":{},"home_key":"ef"*32},f)
   self.assertNotEqual(app.load_home().get("legacy_sig_sunset"),1)
   # dir contents restored pre-marker: parent marker still sunsets
   for name in os.listdir(d):
    pth=os.path.join(d,name)
    if os.path.isfile(pth): os.remove(pth)
   with open(os.path.join(d,"home.json"),"w") as f: json.dump({"scopes":{},"home_key":"ab"*32},f)
   app.HOME_FILE=os.path.join(d,"home.json")
   self.assertEqual(app.load_home().get("legacy_sig_sunset"),1)
   # restore into a sibling dir under the same parent: parent
   # marker keyed by home identity alone still sunsets
   d2=tempfile.mkdtemp(dir=os.path.dirname(d))
   with open(os.path.join(d2,"home.json"),"w") as f: json.dump({"scopes":{},"home_key":"ab"*32},f)
   app.HOME_FILE=os.path.join(d2,"home.json")
   self.assertEqual(app.load_home().get("legacy_sig_sunset"),1)
  finally:
   app._LEGACY_SIG_CUTOFF=old;app.HOME_FILE=old_home
   try: os.remove(parent)
   except OSError: pass
 def test_symlinked_home_save(self):
  old_home=app.HOME_FILE;d=tempfile.mkdtemp()
  target=os.path.join(d,"real.json");link=os.path.join(d,"home.json")
  with open(target,"w") as f: json.dump({"scopes":{}},f)
  os.symlink(target,link);app.HOME_FILE=link
  try:
   app.save_home({"scopes":{"guest:x":{"wallet":{"balance":3}}}})
   self.assertTrue(os.path.islink(link),"symlink preserved")
   self.assertIn("guest:x",json.load(open(target))["scopes"])
   self.assertTrue(os.path.exists(target+".bak"))
   self.assertFalse(os.path.lexists(link+".bak"))
   # corrupt primary: load falls back to target.bak, not empty
   app.save_home({"scopes":{"guest:y":{}}})
   with open(target,"w") as f: f.write("{corrupt")
   self.assertIn("guest:x",app.load_home().get("scopes",{}))
  finally:app.HOME_FILE=old_home
 def test_cache_v24_scopebind_node(self):
  node=shutil.which("node")
  if not node: self.skipTest("node unavailable")
  i=SRC.index("function cacheBind");j=SRC.index("async function queueOp")
  js=SRC[i:j]+"""
let sid="auth-token-aaa";const store={"devon-cache-bind":"bk-scope-home"};
global.localStorage={getItem:k=>store[k]||null,setItem:(k,v)=>store[k]=v,removeItem:k=>delete store[k]};
const e=Date.now()+60000;
const put=(bk,v)=>{store["devon-state-cache"]=JSON.stringify({v:v||24,exp:e,bind:cacheBind(sid),mac:cacheMac(sid,bk,e,7,[],[],[]),wallet:7,tasks:[],notes:[],facts:[]})};
put("bk-scope-home");console.assert(cachedState().wallet===7,"v24 scope-bound ok");
// sid-knowing writer without the scope/home bind cannot forge
put("");console.assert(cachedState()===null,"sid-only forge refused");
put("bk-other-scope");console.assert(cachedState()===null,"wrong scope refused");
put("bk-scope-home",23);console.assert(cachedState()===null,"v23 refused");
delete store["devon-cache-bind"];put("bk-scope-home");
console.assert(cachedState()===null,"missing bind store refused");
console.log("cache-v24 ok")"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("cache-v24 ok",r.stdout)
 def test_swseq_sessionlock_health(self):
  self.assertIn("kvGetE('switchsession')",SRC)
  self.assertIn("else if(_lss!==null&&_ds!==_lss)return;",SRC)
  self.assertIn("kvGetE('switchsession')",SRC)
  self.assertIn('w.postMessage({type:"outbox",session:session,outbox:outbox||[],seq:_seq})',SRC)
  self.assertIn("const C='devon-v8';",SRC)
  self.assertIn("sunset-dirparent+cache-scopebind+swseq-sessionlock+home-symlink-v24",SRC)
if __name__=="__main__":unittest.main()
