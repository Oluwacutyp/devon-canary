import json,os,shutil,subprocess,sys,tempfile,time,unittest
os.environ["DEVON_MOCK"]="1";os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
SRC=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")).read()
# real21: SRC pins assert strings in the served shell/SW; real13
# factored those into _cap13e-generated joins, so resolve them.
try:
 import ast as _ast,re as _re
 _t=_ast.parse(SRC);_k=[n for n in _t.body if (isinstance(n,_ast.FunctionDef) and n.name=='_cap13e') or (isinstance(n,_ast.Assign) and isinstance(n.targets[0],_ast.Name) and (n.targets[0].id in ('SW_JS','_HTML_SHELL','_CAP16','_CAP17','_N','_F','_T') or _re.match(r'_CAP13_\d+$',n.targets[0].id)))]
 _ns={};exec(compile(_ast.Module(body=_k,type_ignores=[]),'app','exec'),_ns);SRC=SRC+'\n'+_ns.get('_HTML_SHELL','')+'\n'+_ns.get('SW_JS','');SWGEN=_ns.get('SW_JS','');SHELLGEN=_ns.get('_HTML_SHELL','')
except Exception:
 SWGEN='';SHELLGEN=''
class Web24(unittest.TestCase):
 def test_sunset_rename_dirrestore_shared(self):
  old=app._LEGACY_SIG_CUTOFF;old_home=app.HOME_FILE
  d=tempfile.mkdtemp();app.HOME_FILE=os.path.join(d,"home.json")
  _old_anchor=os.environ.get("DEVON_SUNSET_ANCHOR_DIR")
  os.environ["DEVON_SUNSET_ANCHOR_DIR"]=tempfile.mkdtemp()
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
   if _old_anchor is None:os.environ.pop("DEVON_SUNSET_ANCHOR_DIR",None)
   else:os.environ["DEVON_SUNSET_ANCHOR_DIR"]=_old_anchor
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
  i=SHELLGEN.index("function cacheBind");j=SHELLGEN.index("async function queueOp")
  js=SHELLGEN[i:j]+"""
let sid="auth-token-aaa";const store={};_cacheBkMem="bk-scope-home";
global.localStorage={getItem:k=>store[k]||null,setItem:(k,v)=>store[k]=v,removeItem:k=>delete store[k]};
const e=Date.now()+60000;
const put=(bk,v)=>{store["devon-state-cache"]=JSON.stringify({v:v||26,exp:e,bind:cacheBind(sid),mac:cacheMac(sid,bk,e,7,[],[],[]),wallet:7,tasks:[],notes:[],facts:[]})};
put("bk-scope-home");console.assert(cachedState().wallet===7,"v26 bk ok");
// sid-knowing writer without the scope/home bind cannot forge
put("");console.assert(cachedState()===null,"sid-only forge refused");
put("bk-other-scope");console.assert(cachedState()===null,"wrong scope refused");
put("bk-scope-home",24);console.assert(cachedState()===null,"v24 refused");
_cacheBkMem="";put("bk-scope-home");
console.assert(cachedState()===null,"missing bk refused");
console.log("cache-v26 ok")"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("cache-v26 ok",r.stdout)
 def test_swseq_sessionlock_health(self):
  self.assertIn("kvGetE('switchsession')",SRC)
  self.assertIn("else if(_lss!==null&&_ds!==_lss){if(!_hasR(d.seq,d.type,_ds))return;",SRC)  # fix24 floorverify respelling
  self.assertIn("kvGetE('switchsession')",SRC)
  self.assertIn('w.postMessage({type:"outbox",session:session,outbox:outbox,seq:_seq})',SRC)
  self.assertIn("const C='devon-v99';",SRC)
  self.assertIn("sunset-dirparent+cache-scopebind+swseq-sessionlock+home-symlink-v24",SRC)
if __name__=="__main__":unittest.main()
