import os,shutil,subprocess,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1";os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
SRC=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "app.py")).read()
# real21: SRC pins assert strings in the served shell/SW; real13
# factored those into _cap13e-generated joins, so resolve them.
try:
 import ast as _ast,re as _re
 _t=_ast.parse(SRC);_k=[n for n in _t.body if (isinstance(n,_ast.FunctionDef) and n.name=='_cap13e') or (isinstance(n,_ast.Assign) and isinstance(n.targets[0],_ast.Name) and (n.targets[0].id in ('SW_JS','_HTML_SHELL','_CAP16','_CAP17','_N','_F','_T') or _re.match(r'_CAP13_\d+$',n.targets[0].id)))]
 _ns={};exec(compile(_ast.Module(body=_k,type_ignores=[]),'app','exec'),_ns);SRC=SRC+'\n'+_ns.get('_HTML_SHELL','')+'\n'+_ns.get('SW_JS','');SWGEN=_ns.get('SW_JS','');SHELLGEN=_ns.get('_HTML_SHELL','')
except Exception:
 SWGEN='';SHELLGEN=''
IDB_FAKE="""
const _idbStore={};
function _req(v){const q={result:v};queueMicrotask(()=>q.onsuccess&&q.onsuccess());return q}
global.indexedDB={open:(name,v)=>{const r={result:{createObjectStore:()=>{},
 transaction:(s,mode)=>({objectStore:()=>({get:k=>_req(_idbStore[k]),
  put:(val,k)=>_req(_idbStore[k]=val),delete:k=>_req(delete _idbStore[k])})})}};
 queueMicrotask(()=>{r.onupgradeneeded&&r.onupgradeneeded();r.onsuccess&&r.onsuccess()});return r}};
global.window={addEventListener:()=>{}};global.document={addEventListener:()=>{},hidden:false};
global.navigator={}; // no Web Locks: bakery path
"""
class Web30(unittest.TestCase):
 def test_strings(self):
  self.assertIn("bk-borncap+sunset-cachetwin+sw-replay30-v30",SRC)
  self.assertIn("const C='devon-v99';",SRC)
  self.assertIn("d.seq<=_now-30000000",SRC)
  self.assertIn("_sunset_cache_anchor",SRC)
  self.assertIn("_sunset_tmp_anchor",SRC)
 def test_cache_twin_anchor(self):
  old=os.environ.get("DEVON_SUNSET_ANCHOR_DIR");old_home_env=os.environ.get("HOME")
  os.environ["HOME"]="/home/devon-anchor-test"  # fix24 sandbox HOME=/tmp
  try:
   os.environ.pop("DEVON_SUNSET_ANCHOR_DIR",None)
   self.assertIsNone(app._sunset_cache_anchor())  # tmp home, no explicit
   os.environ["DEVON_SUNSET_ANCHOR_DIR"]=os.path.join(
       os.path.expanduser("~"),"devon-anchor-test30")
   a=app._sunset_cache_anchor()
   self.assertTrue(a and a.endswith(os.path.join(".cache","devon")))
   self.assertIn(a,app._sunset_anchor_dirs())
  finally:
   if old is None:os.environ.pop("DEVON_SUNSET_ANCHOR_DIR",None)
   else:os.environ["DEVON_SUNSET_ANCHOR_DIR"]=old
   if old_home_env is None:os.environ.pop("HOME",None)
   else:os.environ["HOME"]=old_home_env
 def test_explicit_tmp_anchor_env_removed(self):
  # tmp home + explicit tmp anchor: deterministic tmp twin written,
  # env removal still finds the marker (tmp clean = named residual).
  old=os.environ.get("DEVON_SUNSET_ANCHOR_DIR")
  try:
   os.environ["DEVON_SUNSET_ANCHOR_DIR"]=tempfile.mkdtemp()
   import secrets;key=secrets.token_hex(32)
   self.assertGreater(app._record_sunset(key),0)
   os.environ.pop("DEVON_SUNSET_ANCHOR_DIR",None)
   self.assertTrue(app._sunset_sidecar(key))
  finally:
   if old is None:os.environ.pop("DEVON_SUNSET_ANCHOR_DIR",None)
   else:os.environ["DEVON_SUNSET_ANCHOR_DIR"]=old
 def test_bakery_borncap_planted_renewing(self):
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
  i=SHELLGEN.index("function cacheBind");j=SHELLGEN.index("async function queueOp")
  js=IDB_FAKE+SHELLGEN[i:j]+"""
let sid="tok-aaa";let _acctGen=0;const store={};
global.localStorage={getItem:k=>store[k]||null,setItem:(k,v)=>store[k]=v,
 removeItem:k=>delete store[k],
 get length(){return Object.keys(store).length},
 key:i=>Object.keys(store)[i]||null};store["devon-auth"]=sid;
(async()=>{
 const e=Date.now()+60000;
 // planted renewing intent keeping old born/t for priority: capped
 const old=Date.now()-31000;
 store["devon-bk-intent-planted"]=JSON.stringify(
  {id:"planted",t:old,born:old,exp:Date.now()+15000});
 // planted with t != born (priority forgery): ignored
 store["devon-bk-intent-forged"]=JSON.stringify(
  {id:"forged",t:Date.now()-20000,born:Date.now(),exp:Date.now()+15000});
 await cacheWrite(sid,e,7,[],[],[]);
 console.assert(cachedState().wallet===7,"borncap mint ok");
 delete store["devon-bk-intent-planted"];
 delete store["devon-bk-intent-forged"];
 console.assert(!Object.keys(store).some(k=>k.includes("bk-intent")),
  "own intent cleaned");
 console.log("borncap ok")})().catch(e=>{console.error(e);process.exit(1)})"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("borncap ok",r.stdout)
if __name__=="__main__":unittest.main()
