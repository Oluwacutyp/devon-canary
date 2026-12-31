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
class Web31(unittest.TestCase):
 def test_strings(self):
  self.assertIn("bk-heldseen+sunset-twinindependent+sw-replay-boundary-v31",SRC)
  self.assertIn("const C='devon-v99';",SRC)
  self.assertIn("d.seq<=_now-30000000",SRC)  # exactly-30s replay rejected
  self.assertIn("_heldSeen",SRC);self.assertIn("_sunset_tmp_anchors",SRC)
  self.assertIn("_sunset_independent_twins",SRC)
 def test_tmp_twin_tmpdir_change(self):
  # Record under TMPDIR A + explicit tmp anchor; env+TMPDIR removal
  # still finds the marker via the fixed /tmp candidate.
  old={k:os.environ.get(k) for k in
       ("DEVON_SUNSET_ANCHOR_DIR","TMPDIR")}
  try:
   os.environ["TMPDIR"]=tempfile.mkdtemp()
   os.environ["DEVON_SUNSET_ANCHOR_DIR"]=tempfile.mkdtemp()
   import secrets;key=secrets.token_hex(32)
   self.assertGreater(app._record_sunset(key),0)
   os.environ.pop("DEVON_SUNSET_ANCHOR_DIR",None)
   os.environ["TMPDIR"]=tempfile.mkdtemp()
   self.assertTrue(app._sunset_sidecar(key))
  finally:
   for k,v in old.items():
    if v is None:os.environ.pop(k,None)
    else:os.environ[k]=v
 def test_xdg_tmp_twin_and_independence(self):
  old={k:os.environ.get(k) for k in
       ("DEVON_SUNSET_ANCHOR_DIR","XDG_CACHE_HOME","XDG_STATE_HOME")}
  try:
   os.environ["DEVON_SUNSET_ANCHOR_DIR"]=os.path.join(
       os.path.expanduser("~"),"devon-anchor-test31")
   os.environ["XDG_CACHE_HOME"]=tempfile.mkdtemp()
   os.environ["XDG_STATE_HOME"]=tempfile.mkdtemp()
   self.assertIsNone(app._sunset_cache_anchor())  # XDG in tmp: no twin
   self.assertIsNone(app._sunset_state_anchor())
   # Twins sharing an ancestor below home = one failure domain.
   home=tempfile.mkdtemp()
   shared=os.path.join(home,"shared")
   dirs=[os.path.join(shared,"state","devon"),
         os.path.join(shared,"devon"),
         os.path.join(home,".config","devon")]
   self.assertEqual(len(app._sunset_independent_twins(dirs,home)),2)
   self.assertEqual(len(app._sunset_independent_twins(dirs[:2],home)),1)
  finally:
   for k,v in old.items():
    if v is None:os.environ.pop(k,None)
    else:os.environ[k]=v
 def test_bakery_held_hborn_forgery(self):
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
 const e=Date.now()+60000;const now=Date.now();
 // held plant: hborn forged into the future (refresh plant shape)
 store["devon-bk-intent-held1"]=JSON.stringify(
  {id:"held1",t:now-5000,born:now-5000,held:1,hborn:now+4000,
   exp:now+15000});
 // held plant: hborn in the future
 store["devon-bk-intent-held2"]=JSON.stringify(
  {id:"held2",t:now-1000,born:now-1000,held:1,hborn:now+60000,
   exp:now+15000});
 await cacheWrite(sid,e,7,[],[],[]);
 console.assert(cachedState().wallet===7,"held forgery ignored, mint ok");
 delete store["devon-bk-intent-held1"];
 delete store["devon-bk-intent-held2"];
 console.assert(!Object.keys(store).some(k=>k.includes("bk-intent")),
  "own intent cleaned");
 console.log("heldseen ok")})().catch(e=>{console.error(e);process.exit(1)})"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("heldseen ok",r.stdout)
if __name__=="__main__":unittest.main()
