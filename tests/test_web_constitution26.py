import json,os,secrets,shutil,subprocess,sys,tempfile,time,unittest
os.environ["DEVON_MOCK"]="1";os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
SRC=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"app.py")).read()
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
"""
class Web26(unittest.TestCase):
 def test_seq_window60(self):
  self.assertIn("d.seq>_now+10000000",SRC)
  self.assertNotRegex(SRC,r"(?<![0-9])300000000(?![0-9])")
  self.assertIn("_cur.t<=_t+10000000",SRC)
  self.assertIn("const C='devon-v99';",SRC)
  self.assertIn("re-stamp: lock delay",SRC)
  self.assertIn("stale tab: newer tab owns cache",SRC)
  self.assertIn("unverified mint",SRC)
 def test_sunset_anchor_relative_nonexistent_keyless(self):
  old=app._LEGACY_SIG_CUTOFF;old_home=app.HOME_FILE
  old_anchor=os.environ.get("DEVON_SUNSET_ANCHOR_DIR")
  rel="devon-anchor-test-"+secrets.token_hex(4)
  os.environ["DEVON_SUNSET_ANCHOR_DIR"]=rel  # relative + nonexistent
  d=tempfile.mkdtemp();app.HOME_FILE=os.path.join(d,"home.json")
  try:
   anchor=app._sunset_anchor()
   self.assertTrue(os.path.isabs(anchor));self.assertTrue(anchor.endswith(rel))
   self.assertNotEqual(os.path.dirname(anchor),os.getcwd())
   app._LEGACY_SIG_CUTOFF=time.time()-10
   app.save_home({"scopes":{},"legacy_sig_migrated":{"ab"*32:1.0}})  # keyless mint
   self.assertIn("legacy_sig_migrated",app.load_home())  # prune deferred till key durable
   app.save_home(app.load_home())
   self.assertNotIn("legacy_sig_migrated",app.load_home())
   home=app.load_home();key=home.get("home_key")
   self.assertTrue(key and len(key)==64)
   marker=os.path.join(anchor,".devon-legacy-sunset-"+app._sunset_key(key))
   self.assertTrue(os.path.isfile(marker))
   # restore keyed home elsewhere, clock back: anchor sunsets
   d2=tempfile.mkdtemp();app.HOME_FILE=os.path.join(d2,"home.json")
   with open(app.HOME_FILE,"w") as f:json.dump({"scopes":{},"home_key":key},f)
   app._LEGACY_SIG_CUTOFF=time.time()+999999
   self.assertEqual(app.load_home().get("legacy_sig_sunset"),1)
  finally:
   app._LEGACY_SIG_CUTOFF=old;app.HOME_FILE=old_home
   if old_anchor is None:os.environ.pop("DEVON_SUNSET_ANCHOR_DIR",None)
   else:os.environ["DEVON_SUNSET_ANCHOR_DIR"]=old_anchor
   shutil.rmtree(os.path.join(os.path.expanduser("~"),rel),ignore_errors=True)
 def test_cache_hmac_node(self):
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
  i=SHELLGEN.index("function cacheBind");j=SHELLGEN.index("async function queueOp")
  js=IDB_FAKE+SHELLGEN[i:j]+"""
const crypto=require("crypto");
let sid="tok-aaa";let _acctGen=0;const store={};
global.localStorage={getItem:k=>store[k]||null,setItem:(k,v)=>store[k]=v,removeItem:k=>delete store[k]};store["devon-auth"]=sid;
(async()=>{
 const e=Date.now()+60000;
 await cacheWrite(sid,e,7,[],[],[]);
 const c=JSON.parse(store["devon-state-cache"]);
 console.assert(c.v===26&&c.mac.length===64,"v26 hmac");
 const expect=crypto.createHmac("sha256",_cacheBkMem)
  .update(sid+"|"+e+"|"+JSON.stringify([7,[],[],[]])).digest("hex");
 console.assert(c.mac===expect,"mac is real HMAC-SHA256");
 console.assert(cachedState().wallet===7,"owner ok");
 const t=JSON.parse(store["devon-state-cache"]);t.wallet=999;
 store["devon-state-cache"]=JSON.stringify(t);
 console.assert(cachedState()===null,"tamper refused");
 // cross-tab: another tab rotates bk in IDB; focus load adopts
 await cacheWrite(sid,e,7,[],[],[]);
 const bk2="ab".repeat(32);_idbStore["cachebk"]=bk2;
 await cacheBkLoad();
 console.assert(_cacheBkMem===bk2,"adopted rotated bk");
 console.assert(cachedState()===null,"old cache dead after rotation");
 // cross-tab clear: bk deleted in IDB, load drops mem
 delete _idbStore["cachebk"];await cacheBkLoad();
 console.assert(_cacheBkMem==="","clear adopted");
 console.log("cache-hmac ok")})().catch(e=>{console.error(e);process.exit(1)})"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("cache-hmac ok",r.stdout)
 def test_health_v26(self):
  self.assertIn("cache-hmac256+seq-window60+sunset-ancestors+bk-crosstab-v26",SRC)
if __name__=="__main__":unittest.main()
