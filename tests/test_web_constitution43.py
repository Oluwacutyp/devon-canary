import os,re,shutil,subprocess,sys,tempfile,unittest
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
 transaction:(s,mode)=>({objectStore:()=>({get:k=>{if(global._failGet===k){global._failGet=null;const q={};queueMicrotask(()=>q.onerror&&q.onerror());return q}return _req(_idbStore[k])},
  put:(val,k)=>{if(global._failPuts&&global._failPuts.has(k)){const q={};queueMicrotask(()=>q.onerror&&q.onerror());return q}return _req(_idbStore[k]=val)},delete:k=>{if(global._failDel===k){global._failDel=null;const q={};queueMicrotask(()=>q.onerror&&q.onerror());return q}return _req(delete _idbStore[k])}})})}};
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
class Web43(unittest.TestCase):
 def test_strings(self):
  self.assertIn("ownertag+bkheldfirst+nanid+canonid-v43",SRC)
  self.assertIn("ownertag append: guarded base kept only when tagged same-owner",SRC)
  self.assertIn("bkheldfirst: held-first-then-waiting cohort counted",SRC)
  self.assertIn("nanid: falsy NaN/0/false op_id is an id",SRC)
  self.assertIn("canonid: symbol/function/Promise identity-tagged",SRC)
  self.assertIn("memguard: in-memory guard",SRC)
  self.assertIn("bkcumguard: cum-cap steals only from plant-like",SRC)
  self.assertIn("bklegacy: live legacy honoured",SRC)
  self.assertIn("bkfirst",SRC)
  self.assertIn("appendquar merge: quar base id never blocks",SRC)
  self.assertIn("canontag",SRC)
  self.assertIn("extraperstore: no-id canon bags per store",SRC)
  self.assertIn("Budgets (explicit tradeoff",SRC)
  self.assertIn("const C='devon-v99';",SRC)
  self.assertIn("memguard+bkcumguard+appendquar+canontag+extraperstore-v42",SRC)
 def test_whole_script_parses(self):
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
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
function paintOffline(){}
let _fetchRes={results:[]};let _pageBody=null;
async function fetchJsonTimeout(u,opt){_pageBody=opt&&opt.body;return _fetchRes}
function toast(){}function add(){}
const _msgs=[];const _w={postMessage:d=>_msgs.push(d)};
async function swReady(){return{active:_w}}
"""+SHELLGEN[k:m]+SHELLGEN[n:o]+SHELLGEN[o:q]+sw+"""
(async()=>{
 const assert=(c,msg)=>{if(!c)throw new Error(msg)};
 const msg=async d=>{let w;_handlers.message({data:d,source:{postMessage:()=>{}},waitUntil:p=>w=p});await w};
 const reset=()=>{delete _idbStore.switchseq;delete _idbStore.switchsession;delete _idbStore.switchapplied;
  delete _idbStore.outboxblocked;delete _idbStore.outboxblocked2;delete _idbStore.outboxblocked3;global._failPuts=null;global._failDel=null};
 // memguard 6-write stack: session+3 guard+outbox put+outbox del fail -> flush preserves, never cross POST
 reset();_idbStore.session="A";_idbStore.outbox=[{op_id:"a-old"}];
 const s1=Date.now()*1000;
 await msg({type:"outbox",session:"B",outbox:[{op_id:"b-legit"}],seq:s1});
 global._failPuts=new Set(["session","outboxblocked","outboxblocked2","outboxblocked3","outbox"]);
 global._failDel="outbox";
 await msg({type:"session",session:"B",seq:s1});
 global._failPuts=null;global._failDel=null;
 assert(_idbStore.session==="A"&&_idbStore.outbox.length===1,"memguard stack state "+JSON.stringify(_idbStore.outbox));
 // same-session ping must not spend memguard over cross ops
 await msg({type:"session",session:"A",seq:s1+1000});
 let posted=0;global.fetch=async()=>{posted++;return{ok:true,json:async()=>({results:[]})}};
 let threw=false;try{await flushOutbox()}catch(e){threw=true}
 assert(threw&&posted===0&&_idbStore.outbox.length===1,"pendkeep memguard flush preserves no A/b-legit posted="+posted);
 // switch snapshot recovers, legit flushes
 await msg({type:"switch",session:"B",outbox:[{op_id:"b-legit"}],seq:s1+2000});
 global.fetch=async()=>({ok:true,json:async()=>({results:[{status:"done"}]})});
 await flushOutbox();
 assert(_idbStore.session==="B"&&_idbStore.outbox.length===0,"memguard switch recovers");
 // appendquar: quar base dup id does not block legit append, quar base dropped
 reset();const circ={op_id:"dup"};circ.self=circ;
 _idbStore.session="B";_idbStore.outbox=[circ];
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:"dup"}],seq:Date.now()*1000+3000});
 assert(_idbStore.outbox.length===1&&_idbStore.outbox[0].op_id==="dup"&&!_idbStore.outbox[0].self,"appendquar legit kept "+_idbStore.outbox.length);
 let body=null;global.fetch=async(u,opt)=>{body=JSON.parse(opt.body);return{ok:true,json:async()=>({results:[{status:"done"}]})}};
 await flushOutbox();
 assert(body.ops.length===1&&_idbStore.outbox.length===0,"appendquar flush legit");
 // canontag: non-JSON twins distinct, equal non-plain equal
 assert(_ckG({x:NaN})!==_ckG({x:Infinity})&&_ckG({x:Infinity})!==_ckG({x:-Infinity}),"canontag nan/inf");
 assert(_ckG(new Date(0))!==_ckG({})&&_ckG(new Date(0))!==_ckG(new Date(1))&&_ckG(new Date(0))===_ckG(new Date(0)),"canontag date");
 assert(_ckG(new Map([["a",1]]))!==_ckG(new Map([["a",2]]))&&_ckG(new Map([["a",1]]))===_ckG(new Map([["a",1]])),"canontag map");
 assert(_ckG(new Set([1]))!==_ckG([1])&&_ckG(/a/g)!==_ckG(/a/i)&&_ckG(new Number(1))!==_ckG(1)&&_ckG(10n)!==_ckG(10),"canontag set/re/boxed/bigint");
 assert(_ckG({x:1})===_ckG({x:1})&&_ckG({x:null})!==_ckG({x:NaN}),"canontag json unchanged");
 // extraperstore: pend no-id missing + identical main extra mid-flush keeps both
 store["devon-outbox"]="[]";store["devon-outbox-pending"]=JSON.stringify([{a:1}]);
 _fetchRes={results:[null]};
 const _origFetch=fetchJsonTimeout;
 fetchJsonTimeout=async(u,opt)=>{_pageBody=opt&&opt.body;store["devon-outbox"]=JSON.stringify([{a:1}]);return _fetchRes};
 await flushOutboxPage();fetchJsonTimeout=_origFetch;
 assert(JSON.parse(store["devon-outbox"]).length===1&&JSON.parse(store["devon-outbox-pending"]).length===1,
  "extraperstore no-id both kept main="+store["devon-outbox"]+" pend="+store["devon-outbox-pending"]);
 // string analogue per-store
 store["devon-outbox"]="[]";store["devon-outbox-pending"]=JSON.stringify(["aa"]);
 _fetchRes={results:[null]};
 fetchJsonTimeout=async(u,opt)=>{store["devon-outbox"]=JSON.stringify(["aa"]);return _fetchRes};
 await flushOutboxPage();fetchJsonTimeout=_origFetch;
 assert(JSON.parse(store["devon-outbox"]).length===1&&JSON.parse(store["devon-outbox-pending"]).length===1,
  "extraperstore string both kept main="+store["devon-outbox"]+" pend="+store["devon-outbox-pending"]);
 // memguard append under sentinel: base cross ops dropped, append only POSTs
 reset();_idbStore.session="A";_idbStore.outbox=[{op_id:"b-legit"}];_idbStore.outboxblocked="1";
 await msg({type:"switch",session:"A",outboxAppend:[{op_id:"a-new"}],seq:Date.now()*1000+4000});
 body=null;global.fetch=async(u,opt)=>{body=JSON.parse(opt.body);return{ok:true,json:async()=>({results:[{status:"done"}]})}};
 await flushOutbox();
 assert(body.session==="A"&&body.ops.length===1&&body.ops[0].op_id==="a-new","append guard base-empty "+JSON.stringify(body));
 // ownertag: guarded same-owner base preserved on append, cross dropped (above)
 reset();_idbStore.session="A";await msg({type:"switch",session:"A",outbox:[{op_id:"a-old"}],seq:Date.now()*1000+5000});
 _idbStore.outboxblocked="1";
 await msg({type:"switch",session:"A",outboxAppend:[{op_id:"a-new"}],seq:Date.now()*1000+6000});
 assert(_idbStore.outbox.length===2,"ownertag same-owner base kept "+JSON.stringify(_idbStore.outbox));
 // nanid: NaN op_id append dup dedupes, 0/false distinct ids kept
 reset();_idbStore.session="A";_idbStore.outbox=[{op_id:NaN}];
 await msg({type:"switch",session:"A",outboxAppend:[{op_id:NaN},{op_id:0},{op_id:false}],seq:Date.now()*1000+7000});
 assert(_idbStore.outbox.length===3,"nanid dup dropped falsy ids kept "+_idbStore.outbox.length);
 // canonid: same-desc symbols / same-source closures / promises distinct, same stable
 const _s1=Symbol("x"),_s2=Symbol("x");const _f1=()=>1,_f2=()=>1;
 assert(_ckG(_s1)!==_ckG(_s2)&&_ckG(_s1)===_ckG(_s1),"canonid symbol");
 assert(_ckG(_f1)!==_ckG(_f2)&&_ckG(_f1)===_ckG(_f1),"canonid function");
 assert(_ckG(Promise.resolve(1))!==_ckG(Promise.resolve(1)),"canonid promise");
 // bkfirst: uncontested bakery lock holds fast (no settle timer wait)
 const _t0=Date.now();let _bkRan=false;
 await _cacheBkLock(async()=>{_bkRan=true});
 assert(_bkRan&&Date.now()-_t0<2000,"bkfirst fast hold "+(Date.now()-_t0));
 console.log("web43 ok")})().catch(e=>{console.error(e);process.exit(1)})
"""
  with tempfile.NamedTemporaryFile("w",suffix=".js",delete=False) as _f:_f.write(js);_p=_f.name
  r=subprocess.run([node,_p],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr+r.stdout);self.assertIn("web43 ok",r.stdout)
if __name__=="__main__":unittest.main()
