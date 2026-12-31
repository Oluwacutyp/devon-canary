import os,shutil,subprocess,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1";os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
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
  put:(val,k)=>{if(global._failPut===k){global._failPut=null;const q={};queueMicrotask(()=>q.onerror&&q.onerror());return q}return _req(_idbStore[k]=val)},delete:k=>_req(delete _idbStore[k])})})}};
 queueMicrotask(()=>{r.onupgradeneeded&&r.onupgradeneeded();r.onsuccess&&r.onsuccess()});return r}};
global.window={addEventListener:()=>{}};global.document={addEventListener:()=>{},hidden:false};
Object.defineProperty(global,"navigator",{value:{onLine:true},configurable:true});
const _handlers={};
global.self={addEventListener:(t,f)=>_handlers[t]=f,
 registration:{showNotification:async()=>{}},clients:{matchAll:async()=>[]},
 skipWaiting:()=>{}};
global.caches={open:async()=>({addAll:async()=>{},put:async()=>{}}),
 keys:async()=>[],delete:async()=>true,match:async()=>null};
"""
class Web36(unittest.TestCase):
 def test_strings(self):
  self.assertIn("bk-heldstale+flush-dedupe+legacy-del-v36",SRC)
  self.assertIn("const C='devon-v99';",SRC)
  self.assertIn("_hb-_born>604800000",SRC)
  self.assertIn("_heldAccum>=(_now>_deadline-40000?10000:100000)",SRC)  # rotating held continuous cap
  self.assertIn("_swOb=outboxSnapshotStrict()",SRC)  # queue valid+pending
  self.assertIn("_swOb2=outboxSnapshotStrict()",SRC)
  self.assertIn("!Array.isArray(outbox))_ob2=outbox",SRC)  # retry repair
  self.assertIn("legacy flip w/o outbox leg: checked clear",SRC)
  self.assertIn("missing/short results: keep",SRC)
  self.assertIn("dup across stores: main owns retention",SRC)
  self.assertIn("stale hb first: must not refresh",SRC)
  self.assertIn("retention dedupe within store",SRC)
  self.assertIn("omitted-preserve: nothing to roll back",SRC)
  self.assertIn("distinct strings, distinct ids",SRC)
 def test_whole_script_parses(self):
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
  import re
  scripts=re.findall(r"<script>(.*?)</script>",SRC,re.S)
  sw=SWGEN  # fix128: generated SW (capability-real13 factored raw)
  for name,js in [("page",max(scripts,key=len)),("sw",sw)]:
   with tempfile.NamedTemporaryFile("w",suffix=".js",delete=False) as f:
    f.write(js);path=f.name
   r=subprocess.run([node,"--check",path],capture_output=True,text=True,timeout=30)
   self.assertEqual(r.returncode,0,name+": "+r.stderr[:500])
 def test_execution(self):
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
  i=SHELLGEN.index("function outboxOps()");j=SHELLGEN.index("function _sha256Bytes")
  k=SHELLGEN.index("let _swAckSeq=0;");m=SHELLGEN.index("function acctSwitchClear")
  n=SHELLGEN.index("function cacheBind");o=SHELLGEN.index("async function queueOp")
  q=SHELLGEN.index("async function offlineBrain")
  sw=SWGEN  # fix128: generated SW (capability-real13 factored raw)
  js=IDB_FAKE+SHELLGEN[i:j]+"""
let sid="tok-aaa";let _acctGen=0;const store={};
global.localStorage={getItem:k=>store[k]||null,setItem:(k,v)=>store[k]=v,
 removeItem:k=>delete store[k],
 get length(){return Object.keys(store).length},
 key:i=>Object.keys(store)[i]||null};store["devon-auth"]=sid;
const _timers=[];const _realST=setTimeout;
global.setTimeout=(fn,ms)=>{_timers.push(fn);return _timers.length};
function paintOffline(){}
let _fetchRes={results:[]};
async function fetchJsonTimeout(){return _fetchRes}
function toast(){}function add(){}
const _msgs=[];const _w={postMessage:d=>_msgs.push(d)};
async function swReady(){return{active:_w}}
"""+SHELLGEN[k:m]+SHELLGEN[n:o]+SHELLGEN[o:q]+sw+"""
(async()=>{
 const assert=(c,msg)=>{if(!c)throw new Error(msg)};
 // snapshot dedupe: corrupt pending [p,p] -> append [p]; valid dup across stores once
 store["devon-outbox"]="{corrupt";
 store["devon-outbox-pending"]=JSON.stringify([{op_id:"p"},{op_id:"p"}]);
 let snap=outboxSnapshotStrict();
 assert(snap.append.length===1,"corrupt pending deduped");
 store["devon-outbox"]=JSON.stringify([{op_id:"x"},{op_id:"p"}]);
 snap=outboxSnapshotStrict();
 assert(snap.map(m=>m.op_id).join()==="x,p","valid+pending deduped "+JSON.stringify(snap));
 // queue valid main + pending: SW snapshot includes pending once
 _msgs.length=0;
 await queueOp({op_id:"new",kind:"chat",text:"hi"});
 let swm=_msgs.filter(d=>d.type==="switch").pop();
 assert(swm.outbox.map(m=>m.op_id).join()==="x,p,new",
  "queue snapshot includes pending "+JSON.stringify(swm.outbox));
 // flush missing results: keep unconfirmed; dup across stores retained in main only
 store["devon-outbox"]=JSON.stringify([{op_id:"y"}]);
 store["devon-outbox-pending"]=JSON.stringify([{op_id:"y"},{op_id:"p"}]);
 _fetchRes={results:[]};
 await flushOutboxPage();
 assert(store["devon-outbox"]==='[{"op_id":"y"}]',"missing results keep main");
 assert(store["devon-outbox-pending"]==='[{"op_id":"p"}]',
  "dup retention main only "+store["devon-outbox-pending"]);
 // retry after LS repair: orig append survives repaired [] snapshot
 _msgs.length=0;_timers.length=0;
 store["devon-outbox"]="{corrupt";
 swSwitch(_w,sid,{append:[{op_id:"a"}]});
 store["devon-outbox"]="[]";store["devon-outbox-pending"]="[]";
 while(_timers.length)_timers.shift()();
 const switches=_msgs.filter(d=>d.type==="switch");
 assert(switches.length===4,"initial+3 retries "+switches.length);
 assert(switches.every(d=>d.outboxAppend&&d.outboxAppend[0].op_id==="a"&&!("outbox" in d)),
  "retry repair keeps append, never [] "+JSON.stringify(switches));
 global.setTimeout=_realST;
 // SW legacy session flip without outbox leg clears old ops
 const send=async d=>{let p;_handlers.message({data:d,
  source:{postMessage:()=>{}},waitUntil:x=>p=x});await p};
 let seq=Date.now()*1000;
 await send({type:"switch",session:"A",seq:seq,outbox:[{op_id:"a-secret"}]});
 assert(_idbStore.session==="A"&&_idbStore.outbox.length===1,"sw A set");
 await send({type:"session",session:"B",seq:seq+=1000});
 assert(_idbStore.session==="B"&&_idbStore.outbox.length===0,
  "legacy flip clears old ops "+JSON.stringify(_idbStore.outbox));
 // legit triple retains: outbox leg, session leg, switch
 await send({type:"outbox",session:"C",seq:seq+=1000,outbox:[{op_id:"x"}]});
 await send({type:"session",session:"C",seq:seq});
 await send({type:"switch",session:"C",seq:seq,outbox:[{op_id:"x"}]});
 assert(_idbStore.session==="C"&&_idbStore.outbox.length===1&&
  _idbStore.outbox[0].op_id==="x","legit triple retained");
 // B-1: legacy clear put fails -> session must not flip; retry same seq works
 await send({type:"switch",session:"A",seq:seq+=1000,outbox:[{op_id:"a-secret"}]});
 global._failPut="outbox";
 await send({type:"session",session:"B",seq:seq+=1000});
 assert(_idbStore.session==="A"&&(!_idbStore.outbox||_idbStore.outbox.length===0),
  "clear fail: no flip, delete fallback "+_idbStore.session);
 await send({type:"session",session:"B",seq:seq});
 assert(_idbStore.session==="B"&&_idbStore.outbox.length===0,"clear retry flips clean");
 // B-1: outbox-leg put fails -> un-recorded, session leg clears
 await send({type:"switch",session:"A",seq:seq+=1000,outbox:[{op_id:"a2"}]});
 global._failPut="outbox";
 await send({type:"outbox",session:"C",seq:seq+=1000,outbox:[]});
 await send({type:"session",session:"C",seq:seq});
 assert(_idbStore.session==="C"&&_idbStore.outbox.length===0,
  "failed outbox leg: session leg clears "+JSON.stringify(_idbStore.outbox));
 // B-1: empty prev session + ops -> clear on flip
 _idbStore.session="";_idbStore.outbox=[{op_id:"orphan"}];
 await send({type:"session",session:"B",seq:seq+=1000});
 assert(_idbStore.session==="B"&&_idbStore.outbox.length===0,"empty prev clears");
 // flush dup within store retained once; distinct strings distinct ids
 store["devon-outbox"]=JSON.stringify([{op_id:"y"},{op_id:"y"},"aa","bb"]);
 store["devon-outbox-pending"]=JSON.stringify([{op_id:"p"},{op_id:"p"}]);
 let _sent=null;const _fj=fetchJsonTimeout;
 _fetchRes={results:[]};
 await flushOutboxPage();
 assert(JSON.parse(store["devon-outbox"]).filter(m=>m&&m.op_id==="y").length===1,"dup main retained once "+store["devon-outbox"]);
 assert(JSON.parse(store["devon-outbox-pending"]).length===1,"dup pending retained once");
 // omitted-preserve session fail: preserved ops not wiped (R4)
 await send({type:"switch",session:"A",seq:seq+=1000,outbox:[{op_id:"keep"}]});
 global._failPut="session";
 await send({type:"switch",session:"A",seq:seq+=1000});
 assert(_idbStore.outbox&&_idbStore.outbox.length===1&&_idbStore.outbox[0].op_id==="keep","omitted preserve survives session fail "+JSON.stringify(_idbStore));
 // holder queued 700s blocks (24h cap), acquires after removal
 const now=Date.now();
 store["devon-bk-intent-holder7"]=JSON.stringify(
  {id:"holder7",t:now-700000,born:now-700000,held:1,hborn:now,exp:now+15000});
 let done=false;
 const p=cacheWrite(sid,Date.now()+60000,7,[],[],[]).then(()=>done=true);
 await new Promise(r=>setTimeout(r,1200));
 assert(!done,"queued-700s holder blocks");
 delete store["devon-bk-intent-holder7"];
 await p;assert(done&&cachedState().wallet===7,"acquires after holder");
 console.log("web36 ok")})().catch(e=>{console.error(e);process.exit(1)})"""
  with tempfile.NamedTemporaryFile("w",suffix=".js",delete=False) as _f:_f.write(js);_p=_f.name
  r=subprocess.run([node,_p],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr+r.stdout);self.assertIn("web36 ok",r.stdout)
if __name__=="__main__":unittest.main()
