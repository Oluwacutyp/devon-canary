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
class Web32(unittest.TestCase):
 def test_strings(self):
  self.assertIn("bk-tfreeze+sw-poisonrecover+sunset-markerowner-v32",SRC)
  self.assertIn("const C='devon-v99';",SRC)
  self.assertIn("_intentSeen",SRC)  # frozen/demoted intent priority
  self.assertIn("_ls>=_now+1500000&&d.seq<_ls",SRC)  # poison recovery
  self.assertIn("switch-ack",SRC)
 def test_root_common_twins(self):
  # Common prefix '/' is an ancestor of home: independent, not 1.
  self.assertEqual(len(app._sunset_independent_twins(
      ["/a/devon","/b/devon"],home="/home/user")),2)
 def test_planted_tmp_marker_content(self):
  import secrets
  key=secrets.token_hex(32);k=app._sunset_key(key)
  anchor="/tmp/devon-sunset-anchor"
  os.makedirs(anchor,exist_ok=True)
  path=os.path.join(anchor,".devon-legacy-sunset-"+k)
  # Fresh home: sibling tests sharing this process may have recorded
  # a legitimate basename marker beside the shared HOME_FILE, which
  # correctly makes _sunset_sidecar true for any key. Isolate so
  # only the planted keyed tmp marker can decide.
  old_home=app.HOME_FILE
  app.HOME_FILE=os.path.join(tempfile.mkdtemp(),"home.json")
  try:
   with open(path,"w") as f:f.write("planted\n")
   self.assertFalse(app._sunset_sidecar(key))  # wrong content: fake
   with open(path,"w") as f:f.write("1\n")
   self.assertTrue(app._sunset_sidecar(key))  # recorded shape
  finally:
   app.HOME_FILE=old_home
   try:os.remove(path)
   except OSError:pass
 def test_bakery_sliding_backdate_plant(self):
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
 const t0=Date.now();
 // Sliding-backdate plant: refreshes t=born=now-89.5s forever.
 const plant=()=>{const now=Date.now();
  store["devon-bk-intent-slide1"]=JSON.stringify(
   {id:"slide1",t:now-89500,born:now-89500,exp:now+15000})};
 plant();const iv=setInterval(plant,100);
 await cacheWrite(sid,Date.now()+60000,7,[],[],[]);
 clearInterval(iv);
 const dt=Date.now()-t0;
 console.assert(cachedState().wallet===7,"mint ok past sliding plant");
 console.assert(dt<10000,"frozen t dies at floor, dt="+dt);
 console.log("tfreeze ok "+dt)})().catch(e=>{console.error(e);process.exit(1)})"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("tfreeze ok",r.stdout)
if __name__=="__main__":unittest.main()
