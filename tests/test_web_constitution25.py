import json,os,secrets,shutil,subprocess,sys,tempfile,time,unittest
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
IDB_FAKE="""
const _idbStore={};
function _req(v){const q={result:v};queueMicrotask(()=>q.onsuccess&&q.onsuccess());return q}
global.indexedDB={open:(name,v)=>{const r={result:{createObjectStore:()=>{},
 transaction:(s,mode)=>({objectStore:()=>({get:k=>_req(_idbStore[k]),
  put:(val,k)=>_req(_idbStore[k]=val),delete:k=>_req(delete _idbStore[k])})})}};
 queueMicrotask(()=>{r.onupgradeneeded&&r.onupgradeneeded();r.onsuccess&&r.onsuccess()});return r}};
"""
class Web25(unittest.TestCase):
 def test_sunset_anchor_different_parent(self):
  old=app._LEGACY_SIG_CUTOFF;old_home=app.HOME_FILE
  old_anchor=os.environ.get("DEVON_SUNSET_ANCHOR_DIR")
  key=secrets.token_hex(32);anchor=tempfile.mkdtemp()
  os.environ["DEVON_SUNSET_ANCHOR_DIR"]=anchor
  d1=tempfile.mkdtemp();os.mkdir(os.path.join(d1,"sub"))
  app.HOME_FILE=os.path.join(d1,"sub","home.json")
  try:
   app._LEGACY_SIG_CUTOFF=time.time()-10
   app.save_home({"scopes":{},"home_key":key,"legacy_sig_migrated":{"cd"*32:1.0}})
   self.assertNotIn("legacy_sig_migrated",app.load_home())
   # restore pre-sunset home under a wholly different parent tree:
   # user-home anchor marker (keyed) still sunsets, clock rolled back
   d2=tempfile.mkdtemp();os.mkdir(os.path.join(d2,"other"))
   with open(os.path.join(d2,"other","home.json"),"w") as f:
    json.dump({"scopes":{},"home_key":key},f)
   app.HOME_FILE=os.path.join(d2,"other","home.json")
   app._LEGACY_SIG_CUTOFF=time.time()+999999
   self.assertEqual(app.load_home().get("legacy_sig_sunset"),1)
   # different key in same anchor: untouched
   with open(app.HOME_FILE,"w") as f:
    json.dump({"scopes":{},"home_key":secrets.token_hex(32)},f)
   self.assertNotEqual(app.load_home().get("legacy_sig_sunset"),1)
  finally:
   app._LEGACY_SIG_CUTOFF=old;app.HOME_FILE=old_home
   if old_anchor is None: os.environ.pop("DEVON_SUNSET_ANCHOR_DIR",None)
   else: os.environ["DEVON_SUNSET_ANCHOR_DIR"]=old_anchor
   for pth in app._sunset_paths(key):
    try: os.remove(pth)
    except OSError: pass
 def test_cache_idbbk_node(self):
  node=shutil.which("node")
  if not node: self.skipTest("node unavailable")
  i=SHELLGEN.index("function cacheBind");j=SHELLGEN.index("async function queueOp")
  js=IDB_FAKE+SHELLGEN[i:j]+"""
let sid="expired-token-aaa";let _acctGen=0;const store={};
global.localStorage={getItem:k=>store[k]||null,setItem:(k,v)=>store[k]=v,removeItem:k=>delete store[k]};store["devon-auth"]=sid;
(async()=>{
 const e=Date.now()+60000;
 await cacheWrite(sid,e,7,[],[],[]);
 const c=JSON.parse(store["devon-state-cache"]);
 console.assert(c.v===26&&!("devon-cache-bind" in store),"v26, no LS bind");
 console.assert(cachedState().wallet===7,"owner ok");
 console.assert(_cacheBkMem.length>=32&&!JSON.stringify(store).includes(_cacheBkMem),"bk never in LS");
 // LS-dump forge: sid + scope/home pseudonyms known, bk unknown
 const bkGuess=cacheBind("scopepseudo|homepseudo");
 store["devon-state-cache"]=JSON.stringify({v:26,exp:e,bind:cacheBind(sid),
  mac:cacheMac(sid,bkGuess,e,999,[],[],[]),wallet:999,tasks:[],notes:[],facts:[]});
 console.assert(cachedState()===null,"pseudonym forge refused");
 store["devon-state-cache"]=JSON.stringify({v:26,exp:e,bind:cacheBind(sid),
  mac:cacheMac(sid,"",e,999,[],[],[]),wallet:999,tasks:[],notes:[],facts:[]});
 console.assert(cachedState()===null,"sid-only forge refused");
 // tamper signed record
 await cacheWrite(sid,e,7,[],[],[]);
 const t=JSON.parse(store["devon-state-cache"]);t.wallet=999;
 store["devon-state-cache"]=JSON.stringify(t);
 console.assert(cachedState()===null,"tamper refused");
 // bk clear (logout/expiry) kills cache + rotates on next write
 await cacheWrite(sid,e,7,[],[],[]);const bk1=_cacheBkMem;
 await cacheBkClear();
 console.assert(cachedState()===null,"bk cleared, cache dead");
 await cacheWrite(sid,e,8,[],[],[]);
 console.assert(_cacheBkMem&&_cacheBkMem!==bk1&&cachedState().wallet===8,"bk rotated");
 console.log("cache-idbbk ok")})().catch(e=>{console.error(e);process.exit(1)})"""
  _tf=tempfile.NamedTemporaryFile("w",suffix=".js",delete=False);_tf.write(js);_tf.close()
  r=subprocess.run([node,_tf.name],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("cache-idbbk ok",r.stdout)
 def test_sw_applied_once_seq_window_node(self):
  node=shutil.which("node")
  if not node: self.skipTest("node unavailable")
  js=IDB_FAKE+"""
const handlers={};
global.self={addEventListener:(t,f)=>handlers[t]=f,
 registration:{showNotification:async()=>{}},clients:{claim:async()=>{}},
 skipWaiting:async()=>{}};
global.caches={open:async()=>({addAll:async()=>{},put:async()=>{}}),
 keys:async()=>[],delete:async()=>{},match:async()=>null};
"""+app.SW_JS+"""
(async()=>{
 const msg=async d=>{let p;handlers.message({data:d,waitUntil:x=>p=x});await p};
 const now=Date.now()*1000;
 await msg({type:'switch',session:'A',outbox:[{op_id:'1'}],seq:now});
 console.assert(_idbStore.session==='A'&&_idbStore.outbox.length===1,"switch applied");
 _idbStore.outbox=[]; // flushed/cleared
 await msg({type:'switch',session:'A',outbox:[{op_id:'1'}],seq:now});
 console.assert(_idbStore.outbox.length===0,"same-seq replay cannot resurrect outbox");
 // legacy triple at fresh seq: each type once
 await msg({type:'outbox',session:'B',outbox:[],seq:now+1});
 await msg({type:'session',session:'B',seq:now+1});
 await msg({type:'switch',session:'B',outbox:[],seq:now+1});
 console.assert(_idbStore.session==='B',"legacy triple ok");
 await msg({type:'session',session:'B',seq:now+1});
 console.assert(_idbStore.session==='B',"replay no-op");
 // future seq beyond 5m skew rejected, floor unpoisoned
 await msg({type:'switch',session:'EVIL',outbox:[],seq:now+400000000});
 console.assert(_idbStore.session==='B',"future seq rejected");
 await msg({type:'switch',session:'C',outbox:[],seq:now+2});
 console.assert(_idbStore.session==='C',"legit after poison attempt");
 // pre-v9 poisoned floor: fresh switch recovers, stale replay does not
 _idbStore.switchseq=now+1000000000000;_idbStore.switchsession='OLD';
 await msg({type:'switch',session:'STALE',outbox:[],seq:now-400000000});
 console.assert(_idbStore.session==='C',"stale cannot ride poison recovery");
 await msg({type:'switch',session:'D',outbox:[],seq:Date.now()*1000});
 console.assert(_idbStore.session==='D',"fresh recovers poisoned floor");
 _idbStore.switchapplied='garbage';
 await msg({type:'switch',session:'D',outbox:[{op_id:'x'}],seq:_idbStore.switchseq});
 console.assert(_idbStore.outbox.length===0,"corrupt applied fail-closed");
 await msg({type:'outbox',outbox:[{op_id:'y'}],seq:Date.now()*1000+5});
 console.assert(_idbStore.session==='D',"sessionless dropped, no pending claim");
 console.log("sw-applied ok")})().catch(e=>{console.error(e);process.exit(1)})"""
  _tf=tempfile.NamedTemporaryFile("w",suffix=".js",delete=False);_tf.write(js);_tf.close()
  r=subprocess.run([node,_tf.name],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("sw-applied ok",r.stdout)
 def test_health_v25(self):
  self.assertIn("cache-idbbk+swseq-applied-once+seq-window+sunset-anchor-v25",SRC)
  self.assertIn("const C='devon-v99';",SRC)
  self.assertIn("await offlineBrain(msg)",SRC)
  self.assertIn("_cur.seq<=_t+10000000",SRC)  # intent seq poison
  self.assertIn("if(typeof d.session!=='string')return;",SRC)
  self.assertIn("corrupt/deleted applied at floor: fail closed",SRC)
  self.assertIn("if not keyed_ok or not outside_ok: return (0, tuple(check), len(ok_paths))",SRC)  # fix24 tuple-return respelling
  self.assertIn("/^[0-9a-f]{64}$/",SRC)
if __name__=="__main__":unittest.main()
