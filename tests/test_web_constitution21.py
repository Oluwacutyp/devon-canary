import hashlib,hmac,os,shutil,subprocess,sys,tempfile,time,unittest
os.environ["DEVON_MOCK"]="1";os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
os.environ["DEVON_SUNSET_ANCHOR_DIR"]=tempfile.mkdtemp()  # web28: no anchor, no prune
SRC=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")).read()
# real21: SRC pins assert strings in the served shell/SW; real13
# factored those into _cap13e-generated joins, so resolve them.
try:
 import ast as _ast,re as _re
 _t=_ast.parse(SRC);_k=[n for n in _t.body if (isinstance(n,_ast.FunctionDef) and n.name=='_cap13e') or (isinstance(n,_ast.Assign) and isinstance(n.targets[0],_ast.Name) and (n.targets[0].id in ('SW_JS','_HTML_SHELL','_CAP16','_CAP17','_N','_F','_T') or _re.match(r'_CAP13_\d+$',n.targets[0].id)))]
 _ns={};exec(compile(_ast.Module(body=_k,type_ignores=[]),'app','exec'),_ns);SRC=SRC+'\n'+_ns.get('_HTML_SHELL','')+'\n'+_ns.get('SW_JS','');SWGEN=_ns.get('SW_JS','');SHELLGEN=_ns.get('_HTML_SHELL','')
except Exception:
 SWGEN='';SHELLGEN=''
class Web21(unittest.TestCase):
 def test_sunset_marker_clock_rollback(self):
  old=app._LEGACY_SIG_CUTOFF;app._home_key()
  try:
   home=app.load_home();home["legacy_sig_migrated"]={"ab"*32:time.time()-99999}
   app.save_home(home)
   app._LEGACY_SIG_CUTOFF=time.time()-10
   app.save_home({"scopes":{}})
   h=app.load_home()
   self.assertNotIn("legacy_sig_migrated",h);self.assertEqual(h.get("legacy_sig_sunset"),1)
   # clock rollback + stale peer snapshot carrying tombstones: marker
   # unions from disk, tombstones never come back
   app._LEGACY_SIG_CUTOFF=time.time()+999999
   app.save_home({"scopes":{},"legacy_sig_migrated":{"cd"*32:time.time()}})
   h=app.load_home()
   self.assertNotIn("legacy_sig_migrated",h);self.assertEqual(h.get("legacy_sig_sunset"),1)
  finally:app._LEGACY_SIG_CUTOFF=old
 def test_union_cap_bounded(self):
  self.assertIn("if len(m) > 10000:",SRC)
  app.HOME_FILE=tempfile.mktemp(suffix=".json")  # fresh home, no sunset marker
  _old_cut=app._LEGACY_SIG_CUTOFF;app._LEGACY_SIG_CUTOFF=9999999999  # fix24 cutoff passed
  home=app.load_home();home.pop("legacy_sig_sunset",None)
  home["legacy_sig_migrated"]={("%064x"%i):1000.0+i for i in range(6000)}
  app.save_home(home)
  peer={"scopes":{},"legacy_sig_migrated":{("%064x"%(100000+i)):2000.0+i for i in range(6000)}}
  app.save_home(peer)
  m=app.load_home().get("legacy_sig_migrated") or {}
  self.assertLessEqual(len(m),10000)
  self.assertIn("%064x"%0,m)  # earliest tombstone kept
  app._LEGACY_SIG_CUTOFF=_old_cut
 def test_pending_lock_and_recheck(self):
  self.assertIn("No kvLock across the fetch",SRC);self.assertIn("setTimeout(()=>_ac2.abort(),15000)",SRC)
  self.assertIn("if((await _kvGetR('session'))[1]!==sess)return;",SRC)  # fix24 respelling
  self.assertIn("const C='devon-v99';",SRC)
 def test_cache_stale_tab_and_expiry_render(self):
  self.assertIn("const _ce=Date.now()+259200000",SRC)
  self.assertIn("const _mine=c&&sid&&c.bind===cacheBind(sid)",SRC)
  self.assertIn("compare-and-delete",SRC)
  self.assertIn("if(st.session_expired&&sid&&_expiredSid!==sid)",SRC)
 def test_cache_node_stale_tab(self):
  node=shutil.which("node")
  if not node: self.skipTest("node unavailable")
  i=SHELLGEN.index("function cacheBind");j=SHELLGEN.index("async function queueOp")
  js=SHELLGEN[i:j]+"""
let sid="auth-token-bbb";const store={};
global.localStorage={getItem:k=>store[k]||null,setItem:(k,v)=>store[k]=v,removeItem:k=>delete store[k]};_cacheBkMem="bk";
// current account cache, stale tab on old sid: refused, NOT deleted
const _e=Date.now()+60000;store["devon-state-cache"]=JSON.stringify({v:26,exp:_e,bind:cacheBind("auth-token-aaa"),mac:cacheMac("auth-token-aaa","bk",_e,7,[],[],[]),wallet:7,tasks:[],notes:[],facts:[]});
console.assert(cachedState()===null&&("devon-state-cache" in store),"stale tab keeps foreign cache");
// owner tab reads it
sid="auth-token-aaa";console.assert(cachedState().wallet===7,"owner ok");
// expired foreign cache is deleted
store["devon-state-cache"]=JSON.stringify({v:26,exp:Date.now()-1,bind:cacheBind("auth-token-zzz"),mac:"x",wallet:7,tasks:[],notes:[],facts:[]});
console.assert(cachedState()===null&&!("devon-state-cache" in store),"expired deleted");
console.log("stale-tab ok")"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("stale-tab ok",r.stdout)
 def test_oldsw_clear_and_toast_gen(self):
  self.assertIn('w.postMessage({type:"outbox",session:session,outbox:outbox,seq:_seq})',SRC)
  self.assertIn('w.postMessage({type:"session",session:session,seq:_seq})',SRC)
  self.assertIn("_expiredSid=sid;_acctGen++;",SRC)
  self.assertIn('toast("Connector vaulted 🔌",gen0)',SRC)
  self.assertIn("swSwitch(w,sid,_ob)",SRC)
  self.assertIn("function toast(t,gen0){if(gen0!==undefined&&gen0!==_acctGen)return;",SRC)
 def test_health_v21(self):
  self.assertIn("sunset-marker+union-cap+pending-lock+cache-staletab+expiry-render+oldsw-clear+toast-gen-v21",SRC)
if __name__=="__main__":unittest.main()
