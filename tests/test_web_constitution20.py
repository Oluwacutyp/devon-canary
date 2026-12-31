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
class Web20(unittest.TestCase):
 def test_cache_expiry_bind_caps(self):
  self.assertIn("{v:26,exp:exp,bind:cacheBind(cs),",SRC)
  self.assertIn("_ct=(st.tasks||[]).slice(-50).map",SRC)
  self.assertIn("if(!c||c.v!==26||!sid||!_bk||typeof c.exp!==\"number\"",SRC)
  self.assertIn("compare-and-delete",SRC)
 def test_cache_bind_executed_in_node(self):
  node=shutil.which("node")
  if not node: self.skipTest("node unavailable")
  i=SHELLGEN.index("function cacheBind");j=SHELLGEN.index("async function queueOp")
  helpers=SHELLGEN[i:j]
  js=helpers+"""
let sid="guest-token-aaa";const store={};
global.localStorage={getItem:k=>store[k]||null,setItem:(k,v)=>store[k]=v,removeItem:k=>delete store[k]};_cacheBkMem="bk";
// legacy unbound plaintext cache refused + cleared
store["devon-state-cache"]=JSON.stringify({wallet:5,tasks:[],notes:[],facts:["x"]});
console.assert(cachedState()===null&&!("devon-state-cache" in store),"legacy");
// bound + unexpired accepted
const _e=Date.now()+60000;store["devon-state-cache"]=JSON.stringify({v:26,exp:_e,bind:cacheBind(sid),mac:cacheMac(sid,"bk",_e,7,[],[],[]),wallet:7,tasks:[],notes:[],facts:[]});
console.assert(cachedState().wallet===7,"bound ok");
// other account sid: refused + cleared (shared device)
sid="auth-token-bbb";console.assert(cachedState()===null&&("devon-state-cache" in store),"cross-acct refused, kept for owner (web21)");
// expired refused + cleared
sid="guest-token-aaa";
store["devon-state-cache"]=JSON.stringify({v:26,exp:Date.now()-1,bind:cacheBind(sid),mac:"x",wallet:7});
console.assert(cachedState()===null&&!("devon-state-cache" in store),"expired");
// bind is not the sid and differs per sid
console.assert(cacheBind("a")!==cacheBind("b")&&!cacheBind(sid).includes(sid),"bind tag");
console.log("cache-bind ok")"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("cache-bind ok",r.stdout)
 def test_tombstone_prune_after_cutoff_and_cap(self):
  self.assertIn("disk.pop(\"legacy_sig_migrated\", None)",SRC)
  self.assertIn("if len(mig) >= 10000:",SRC)
  old=app._LEGACY_SIG_CUTOFF
  _old_home=app.HOME_FILE;app.HOME_FILE=tempfile.mktemp(suffix=".json")
  _old_anchor=os.environ.get("DEVON_SUNSET_ANCHOR_DIR");os.environ["DEVON_SUNSET_ANCHOR_DIR"]=tempfile.mkdtemp()
  app._LEGACY_SIG_CUTOFF=9999999999  # fix24: cutoff passed; pin pre-sunset
  app._home_key()
  try:
   home=app.load_home();home.pop("legacy_sig_sunset",None);home["legacy_sig_migrated"]={"ab"*32:time.time()-99999}
   app.save_home(home);self.assertIn("legacy_sig_migrated",app.load_home())
   app._LEGACY_SIG_CUTOFF=time.time()-10  # sunset passed
   stale={"scopes":{}};app.save_home(stale)
   self.assertNotIn("legacy_sig_migrated",app.load_home())
   self.assertTrue(app.load_home().get("home_key"))  # key still preserved
  finally:
   app._LEGACY_SIG_CUTOFF=old;app.HOME_FILE=_old_home
   if _old_anchor is None:os.environ.pop("DEVON_SUNSET_ANCHOR_DIR",None)
   else:os.environ["DEVON_SUNSET_ANCHOR_DIR"]=_old_anchor
 def test_sw_flush_mutex(self):
  self.assertIn("function kvLock(fn){const run=_kvChain.then(fn,fn);_kvChain=run.catch(()=>{});return run}",SRC)
  self.assertIn("function flushOutbox(){return kvLock(_flushOutbox)}",SRC)
  self.assertIn("e.waitUntil(kvLock(async()=>{",SRC)
  self.assertIn("setTimeout(()=>_ac.abort(),30000)",SRC)
  self.assertIn("const C='devon-v99';",SRC)
 def test_toast_switch_clear(self):
  self.assertIn("function acctSwitchClear(keepOutbox,keepLocal,draft0){lastState=null;toastClear();",SRC)
  self.assertIn('el.textContent=String(t==null?"":t).slice(0,300)',SRC)
  self.assertIn('el.classList.remove("show");el.textContent=""',SRC)
 def test_breaker20_atomic_switch_no_wedge(self):
  # B1: no separate session/outbox posts remain; switch is atomic
  # web21: legacy session post only inside swSwitch, after outbox
  self.assertEqual(SHELLGEN.count('postMessage({type:"session",session:session,seq:_seq})'),1)
  # web21: one legacy empty-outbox clear for old SWs, inside swSwitch
  self.assertEqual(SHELLGEN.count('postMessage({type:"outbox",session:session,outbox:outbox,seq:_seq}'),1)
  self.assertEqual(SHELLGEN.count('const _swm={type:"switch"'),1)  # web34: only swSwitch posts switch (outbox omitted when corrupt)
  self.assertIn("{const _shc=await _kvGetR('session');if(!_shc[0]&&_shc[1]!==d.session){await kvDel('shown');await kvDel('shown2');",SRC)
  # B2: abort covers body parse; idb always settles; notification raced
  self.assertIn("d=await r.json()}finally{if(_at)clearTimeout(_at)}",SRC)
  self.assertIn("tx.onabort=()=>res(null)",SRC);self.assertIn("r.onblocked=",SRC)
  self.assertIn("new Promise(res=>setTimeout(res,5000))",SRC)
  # residuals: empty-sid bind + type guard + corrupt clear
  self.assertIn("!(c.exp>Date.now())",SRC)
  self.assertIn("!Array.isArray(c.tasks)||!Array.isArray(c.notes)||!Array.isArray(c.facts)",SRC)
 def test_health_v20(self):
  self.assertIn("cache-expiry-bind+tombstone-prune+sw-flush-mutex+toast-switch-clear-v20",SRC)
if __name__=="__main__":unittest.main()
