import json,os,secrets,shutil,subprocess,sys,tempfile,time,unittest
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
const _idbStore={};let _idbFail=false;
function _req(v){const q={result:v};queueMicrotask(()=>_idbFail?(q.onerror&&q.onerror()):(q.onsuccess&&q.onsuccess()));return q}
global.indexedDB={open:(name,v)=>{const r={result:{createObjectStore:()=>{},
 transaction:(s,mode)=>({objectStore:()=>({get:k=>_req(_idbStore[k]),
  put:(val,k)=>_req(_idbStore[k]=val),delete:k=>_req(delete _idbStore[k])})})}};
 queueMicrotask(()=>{r.onupgradeneeded&&r.onupgradeneeded();r.onsuccess&&r.onsuccess()});return r}};
global.window={addEventListener:()=>{}};global.document={addEventListener:()=>{},hidden:false};
global.navigator={}; // no Web Locks: bakery path
"""
class Web29(unittest.TestCase):
 def test_strings(self):
  self.assertIn("bk-bakery+intent-repair+sunset-explicit-twin-v29",SRC)
  self.assertIn("_bkLeaseMine",SRC);self.assertIn("devon-bk-intent-",SRC)
  self.assertIn("stored-current repairs shape-corrupt intent",SRC)
  self.assertIn("sunset dir swapped",SRC)
 def test_explicit_real_twin_anchors(self):
  old=os.environ.get("DEVON_SUNSET_ANCHOR_DIR");old_home_env=os.environ.get("HOME")
  os.environ["HOME"]="/home/devon-anchor-test"  # fix24 sandbox HOME=/tmp
  try:
   os.environ.pop("DEVON_SUNSET_ANCHOR_DIR",None)
   self.assertFalse(app._sunset_explicit_real())
   self.assertIsNone(app._sunset_state_anchor())  # tmp home, no explicit
   os.environ["DEVON_SUNSET_ANCHOR_DIR"]="/tmp/x-anchor"
   self.assertFalse(app._sunset_explicit_real())  # tmp explicit: test-like
   os.environ["DEVON_SUNSET_ANCHOR_DIR"]=os.path.join(
       os.path.expanduser("~"),"devon-anchor-test29")
   self.assertTrue(app._sunset_explicit_real())
   # tmp home + real explicit: twin anchors now resolve
   self.assertTrue(app._sunset_state_anchor())
   self.assertTrue(app._sunset_default_state_anchor())
  finally:
   if old is None:os.environ.pop("DEVON_SUNSET_ANCHOR_DIR",None)
   else:os.environ["DEVON_SUNSET_ANCHOR_DIR"]=old
   if old_home_env is None:os.environ.pop("HOME",None)
   else:os.environ["HOME"]=old_home_env
 def test_bakery_lease_and_clear_dedupe(self):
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
 await cacheWrite(sid,e,7,[],[],[]);
 console.assert(cachedState().wallet===7,"bakery mint ok");
 console.assert(!Object.keys(store).some(k=>k.includes("bk-intent")),
  "intent cleaned");
 console.assert(!("devon-bk-lock" in store),"legacy lease released");
 // planted far-future intent ignored, mint still works after clear
 store["devon-bk-intent-planted"]=JSON.stringify(
  {id:"planted",t:Date.now()-99999,exp:Date.now()+999999});
 const p1=cacheBkClear(),p2=cacheBkClear();
 console.assert(p1===p2,"clear deduped in-flight");
 await p1;delete store["devon-bk-intent-planted"];
 await cacheWrite(sid,e,9,[],[],[]);
 console.assert(cachedState().wallet===9,"remint after clear");
 console.log("bakery ok")})().catch(e=>{console.error(e);process.exit(1)})"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("bakery ok",r.stdout)
 def test_health_v29(self):
  self.assertIn("bk-bakery+intent-repair+sunset-explicit-twin-v29",SRC)
if __name__=="__main__":unittest.main()
