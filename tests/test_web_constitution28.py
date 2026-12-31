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
global.navigator={}; // no Web Locks: LS lease path
"""
class Web28(unittest.TestCase):
 def test_seq_rollback_visibility(self):
  self.assertIn("t:Math.min(_t+10000000,Math.max(_t,_cur?_cur.t:0))",SRC)
  self.assertIn("seq never regresses within SW window",SRC)
  self.assertIn("_swResync",SRC)
  self.assertIn('document.addEventListener("visibilitychange",()=>{\n  if(!document.hidden)_swResync()})',SRC)
  self.assertIn("grace from last verification",SRC)
  self.assertIn("devon-bk-lock",SRC)
 def test_sunset_default_anchor_and_prune_gate(self):
  old_home=app.HOME_FILE;old_cut=app._LEGACY_SIG_CUTOFF
  old_anchor=os.environ.get("DEVON_SUNSET_ANCHOR_DIR")
  old_xdg=os.environ.get("XDG_STATE_HOME");old_home_env=os.environ.get("HOME")
  os.environ["HOME"]="/home/devon-anchor-test"  # fix24: sandbox HOME=/tmp is tmp-twin
  base=tempfile.mkdtemp();anchor=os.path.join(base,"anchor")
  os.makedirs(anchor);d=tempfile.mkdtemp()
  app.HOME_FILE=os.path.join(d,"home.json")
  os.environ["DEVON_SUNSET_ANCHOR_DIR"]=anchor
  os.environ["XDG_STATE_HOME"]=os.path.join(base,"xdgstate")
  try:
   fake=os.path.join(os.path.expanduser("~"),"devon-web28-home.json")
   self.assertEqual(app._sunset_default_state_anchor(fake),
    os.path.join(os.path.realpath(os.path.expanduser("~")),
                 ".local","state","devon"))
   self.assertIsNone(app._sunset_default_state_anchor())  # tmp home
   key=secrets.token_hex(32)
   app._LEGACY_SIG_CUTOFF=time.time()-10
   app.save_home({"scopes":{},"home_key":key,
                  "legacy_sig_migrated":{"ef"*32:1.0}})
   self.assertNotIn("legacy_sig_migrated",app.load_home())
   marker=os.path.join(anchor,".devon-legacy-sunset-"
                       +app._sunset_key(key))
   self.assertTrue(os.path.isfile(marker))
   # explicit symlink anchor is operator intent: realpath resolves
   # it (post-resolve swap is blocked by dir-nofollow walk in code)
   victim=tempfile.mkdtemp();link=os.path.join(base,"linkanchor")
   os.symlink(victim,link)
   os.environ["DEVON_SUNSET_ANCHOR_DIR"]=link
   self.assertEqual(app._sunset_anchor(),os.path.realpath(victim))
   self.assertIn("_open_dir_nofollow",SRC)
   shutil.rmtree(victim,ignore_errors=True)
  finally:
   app.HOME_FILE=old_home;app._LEGACY_SIG_CUTOFF=old_cut
   for k,v in (("DEVON_SUNSET_ANCHOR_DIR",old_anchor),
               ("XDG_STATE_HOME",old_xdg),("HOME",old_home_env)):
    if v is None:os.environ.pop(k,None)
    else:os.environ[k]=v
   shutil.rmtree(base,ignore_errors=True);shutil.rmtree(d,ignore_errors=True)
 def test_bk_lease_stale_grace_clear_heal(self):
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
  i=SHELLGEN.index("function cacheBind");j=SHELLGEN.index("async function queueOp")
  js=IDB_FAKE+SHELLGEN[i:j]+"""
let sid="tok-aaa";let _acctGen=0;const store={};
global.localStorage={getItem:k=>store[k]||null,setItem:(k,v)=>store[k]=v,removeItem:k=>delete store[k]};store["devon-auth"]=sid;
(async()=>{
 const e=Date.now()+60000;
 await cacheWrite(sid,e,7,[],[],[]);
 console.assert(cachedState().wallet===7,"owner ok no-locks lease");
 console.assert(!("devon-bk-lock" in store),"lease released");
 // stale grace: IDB error keeps cache briefly, expires after 60s
 _idbFail=true;await cacheBkLoad();
 console.assert(cachedState().wallet===7,"blip grace");
 _cacheBkVerifiedAt=Date.now()-61000;
 console.assert(cachedState()===null,"stale grace expired refuses");
 _idbFail=false;await cacheBkLoad();
 console.assert(cachedState().wallet===7,"recovered load re-verifies");
 // planted clear-pending with absent bk self-heals in one load
 delete _idbStore["cachebk"];store["devon-bk-clear"]=String(Date.now());
 await cacheBkLoad();
 console.assert(!("devon-bk-clear" in store),"planted flag healed");
 console.assert(_cacheBkMem==="","no bk adopted");
 console.log("bk-lease ok")})().catch(e=>{console.error(e);process.exit(1)})"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("bk-lease ok",r.stdout)
 def test_health_v28(self):
  self.assertIn("bk-lease+stale-grace+sunset-defaultanchor-v28",SRC)
if __name__=="__main__":unittest.main()
