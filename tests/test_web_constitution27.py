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
const _idbStore={};let _idbFail=false;
function _req(v){const q={result:v};queueMicrotask(()=>_idbFail?(q.onerror&&q.onerror()):(q.onsuccess&&q.onsuccess()));return q}
global.indexedDB={open:(name,v)=>{const r={result:{createObjectStore:()=>{},
 transaction:(s,mode)=>({objectStore:()=>({get:k=>_req(_idbStore[k]),
  put:(val,k)=>_req(_idbStore[k]=val),delete:k=>_req(delete _idbStore[k])})})}};
 queueMicrotask(()=>{r.onupgradeneeded&&r.onupgradeneeded();r.onsuccess&&r.onsuccess()});return r}};
global.window={addEventListener:()=>{}};global.document={addEventListener:()=>{},hidden:false};
let _lockTail=Promise.resolve();const _lockNames=[];
global.navigator={locks:{request:(name,fn)=>{_lockNames.push(name);
 const run=_lockTail.then(fn,fn);_lockTail=run.catch(()=>{});return run}}};
"""
class Web27(unittest.TestCase):
 def test_seq_window10_replay_floor(self):
  self.assertIn("d.seq>_now+10000000",SRC)
  self.assertIn("d.seq<=_now-30000000",SRC)  # web31 boundary
  self.assertIn("_cur.t-_t<=10000000",SRC)
  self.assertIn("const C='devon-v99';",SRC)
  self.assertNotRegex(SRC,r"(?<![0-9])60000000(?![0-9])")
  self.assertIn("devon-bk-clear",SRC)
  self.assertIn("stale tab never re-claims SW",SRC)
  self.assertIn("same-bind = clock rollback",SRC)
 def test_sunset_state_anchor_and_off(self):
  old_home=app.HOME_FILE;old_cut=app._LEGACY_SIG_CUTOFF
  old_anchor=os.environ.get("DEVON_SUNSET_ANCHOR_DIR")
  old_xdg=os.environ.get("XDG_STATE_HOME");old_home_env=os.environ.get("HOME")
  os.environ["HOME"]="/home/devon-anchor-test"  # fix24: sandbox HOME=/tmp is tmp-twin
  base=tempfile.mkdtemp();state=os.path.join(base,"state")
  # home NOT under tmp check bypass: HOME_FILE under base (tmp) would
  # skip anchors; point HOME at a non-tmp path via monkeypatched tmp
  d=tempfile.mkdtemp();app.HOME_FILE=os.path.join(d,"home.json")
  os.environ["XDG_STATE_HOME"]=state
  os.environ["DEVON_SUNSET_ANCHOR_DIR"]=""  # empty = unset, not off
  try:
   # tmp home: state anchor skipped (test isolation preserved)
   self.assertIsNone(app._sunset_state_anchor())
   # non-tmp home: XDG_STATE_HOME in tmp is not a real twin (web31)
   fake=os.path.join(os.path.expanduser("~"),"devon-web27-home.json")
   self.assertIsNone(app._sunset_state_anchor(fake))
   os.environ["XDG_STATE_HOME"]=os.path.join(
       os.path.expanduser("~"),".local","state")
   self.assertEqual(app._sunset_state_anchor(fake),
                    os.path.join(os.path.expanduser("~"),
                                 ".local","state","devon"))
   os.environ["DEVON_SUNSET_ANCHOR_DIR"]="off"
   self.assertIsNone(app._sunset_anchor(fake))
   self.assertIsNone(app._sunset_state_anchor(fake))
   os.environ["DEVON_SUNSET_ANCHOR_DIR"]=" OFF "
   self.assertIsNone(app._sunset_anchor(fake))
  finally:
   app.HOME_FILE=old_home;app._LEGACY_SIG_CUTOFF=old_cut
   for k,v in (("DEVON_SUNSET_ANCHOR_DIR",old_anchor),("XDG_STATE_HOME",old_xdg),("HOME",old_home_env)):
    if v is None:os.environ.pop(k,None)
    else:os.environ[k]=v
   shutil.rmtree(base,ignore_errors=True);shutil.rmtree(d,ignore_errors=True)
 def test_bk_mintlock_idb_error_truth(self):
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
  i=SHELLGEN.index("function cacheBind");j=SHELLGEN.index("async function queueOp")
  js=IDB_FAKE+SHELLGEN[i:j]+"""
let sid="tok-aaa";let _acctGen=0;const store={};
global.localStorage={getItem:k=>store[k]||null,setItem:(k,v)=>store[k]=v,removeItem:k=>delete store[k]};store["devon-auth"]=sid;
(async()=>{
 const e=Date.now()+60000;
 await cacheWrite(sid,e,7,[],[],[]);
 console.assert(cachedState().wallet===7,"owner ok");
 console.assert(_lockNames.includes("devon-cachebk"),"mint under web lock");
 const bk1=_cacheBkMem;console.assert(bk1.length===64,"bk minted");
 // transient IDB failure: load keeps mem, cache stays readable
 _idbFail=true;await cacheBkLoad();
 console.assert(_cacheBkMem===bk1,"idb error != clear");
 console.assert(cachedState().wallet===7,"cache survives idb blip");
 _idbFail=false;
 // genuine clear adopted
 delete _idbStore["cachebk"];await cacheBkLoad();
 console.assert(_cacheBkMem==="","absent = clear adopted");
 // ensure with IDB down + no mem: never mints over unknown truth
 _idbFail=true;const r=await cacheBkEnsure();
 console.assert(r==="","no mint over idb error");
 _idbFail=false;
 console.log("bk-mintlock ok")})().catch(e=>{console.error(e);process.exit(1)})"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("bk-mintlock ok",r.stdout)
 def test_health_v27(self):
  self.assertIn("bk-mintlock+idb-error-truth+seq-window10+sunset-stateanchor-v27",SRC)
if __name__=="__main__":unittest.main()
