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
class Web41(unittest.TestCase):
 def test_strings(self):
  self.assertIn("reguard+bksettle+opquar+objid-v41",SRC)
  self.assertIn("reguard: flip-put fail after guard spend",SRC)
  self.assertIn("reguard triple-put fail: clear fallback",SRC)
  self.assertIn("bksettle: throttled settle sleeps eat deadline",SRC)
  self.assertIn("opquar: unserializable crafted ops",SRC)
  self.assertIn("objid: object op_id canon-keyed",SRC)
  self.assertIn("const C='devon-v99';",SRC)
  self.assertIn("itercanon",SRC)
  self.assertIn("bksettle tight: no timer await",SRC)
  self.assertIn("opquar+noidleft write-back",SRC)
  self.assertIn("guardhold+okonly+idtype+canonsafe+bkcum100-v40",SRC)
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
  delete _idbStore.outboxblocked;delete _idbStore.outboxblocked2;delete _idbStore.outboxblocked3;global._failPuts=null};
 // reguard: session flip-put fail after guard spend re-guards, flush preserves no cross, switch recovers
 reset();_idbStore.session="A";_idbStore.outbox=[{op_id:"a-old"}];
 const s1=Date.now()*1000;
 await msg({type:"outbox",session:"B",outbox:[{op_id:"b-legit"}],seq:s1});
 global._failPuts=new Set(["session"]);
 await msg({type:"session",session:"B",seq:s1});
 global._failPuts=null;
 assert(_idbStore.session==="A"&&_idbStore.outboxblocked,"reguard guard back "+JSON.stringify(_idbStore));
 let posted=0;global.fetch=async()=>{posted++;return{ok:true,json:async()=>({results:[]})}};
 let threw=false;try{await flushOutbox()}catch(e){threw=true}
 assert(threw&&posted===0&&_idbStore.outbox.length===1,"pendkeep reguard flush preserves no A/b-legit");
 await msg({type:"switch",session:"B",outbox:[{op_id:"b-legit"}],seq:s1});
 assert(_idbStore.session==="B"&&_idbStore.outbox[0].op_id==="b-legit"&&!_idbStore.outboxblocked,"switch recovers after reguard wipe");
 // reguard triple guard-put fail: clear fallback, no cross left
 reset();_idbStore.session="A";_idbStore.outbox=[{op_id:"a-old"}];
 const s2=Date.now()*1000+10;
 await msg({type:"outbox",session:"B",outbox:[{op_id:"b-legit"}],seq:s2});
 global._failPuts=new Set(["session","outboxblocked","outboxblocked2","outboxblocked3"]);
 await msg({type:"session",session:"B",seq:s2});
 global._failPuts=null;
 assert(_idbStore.session==="A"&&_idbStore.outbox.length===0,"reguard clear fallback "+JSON.stringify(_idbStore.outbox));
 // opquar SW: circular+BigInt quarantined, legit POSTs+retained on missing result
 reset();const circ={op_id:"circ"};circ.self=circ;
 await msg({type:"switch",session:"B",outbox:[circ,{op_id:"big",v:10n},{op_id:"legit"}],seq:Date.now()*1000}); // contentauth legit-establish
 let body=null;global.fetch=async(u,opt)=>{body=JSON.parse(opt.body);return{ok:true,json:async()=>({results:[]})}};
 try{await flushOutbox()}catch(e){}
 assert(body&&body.ops.length===1&&body.ops[0].op_id==="legit","opquar legit only POST "+JSON.stringify(body));
 assert(_idbStore.outbox.length===1&&_idbStore.outbox[0].op_id==="legit","opquar dropped, legit retained");
 // opquar all: no POST, box cleared
 reset();await msg({type:"switch",session:"B",outbox:[circ],seq:Date.now()*1000});let p2=0;global.fetch=async()=>{p2++;return{ok:true,json:async()=>({results:[]})}};
 await flushOutbox();
 assert(p2===0&&_idbStore.outbox.length===0,"opquar all-quarantined clears no POST");
 // objid SW retention: {x:1} vs {y:2} distinct, dup {x:1} collapses
 reset();await msg({type:"switch",session:"B",outbox:[{op_id:{x:1}},{op_id:{y:2}},{op_id:{x:1}}],seq:Date.now()*1000});
 global.fetch=async()=>({ok:true,json:async()=>({results:[]})});
 try{await flushOutbox()}catch(e){}
 assert(_idbStore.outbox.length===2,"objid sw retention "+JSON.stringify(_idbStore.outbox));
 // objid append merge: base {x:1}, append {y:2}+{x:1} -> 2
 reset();const _s41=Date.now()*1000+20;
 await msg({type:"switch",session:"B",outbox:[{op_id:{x:1}}],seq:_s41-10});
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:{y:2}},{op_id:{x:1}}],seq:_s41});
 assert(_idbStore.outbox.length===2,"objid append merge "+JSON.stringify(_idbStore.outbox));
 // page objid + opquar deep LS: legit POSTs, deep dropped on write-back
 let deepStr='{"n":'.repeat(20000)+'1'+'}'.repeat(20000);
 store["devon-outbox"]='[{"op_id":{"x":1}},{"op_id":{"y":2}},'+deepStr+']';
 store["devon-outbox-pending"]="[]";_fetchRes={results:[]};_pageBody=null;
 await flushOutboxPage();
 assert(_pageBody&&JSON.parse(_pageBody).ops.length===2,"page opquar legit POST "+(_pageBody||"").slice(0,120));
 assert(JSON.parse(store["devon-outbox"]).length===2,"page objid retained deep dropped "+store["devon-outbox"].slice(0,120));
 // objid deep-3500 distinct object op_ids retained both (itercanon)
 const deepId=v=>{let o={v};for(let i=0;i<3500;i++)o={n:o};return o};
 reset();await msg({type:"switch",session:"B",outbox:[{op_id:deepId(1)},{op_id:deepId(2)}],seq:Date.now()*1000});
 global.fetch=async()=>({ok:true,json:async()=>({results:[]})});
 try{await flushOutbox()}catch(e){}
 assert(_idbStore.outbox.length===2,"objid deep distinct "+_idbStore.outbox.length);
 // page deep-3500 legit no-id kept, quar deep dropped (ser write-back)
 let deep35='{"n":'.repeat(3500)+'1'+'}'.repeat(3500);
 store["devon-outbox"]='['+deep35+','+deepStr+']';
 store["devon-outbox-pending"]="[]";_fetchRes={results:[]};
 await flushOutboxPage();
 assert(JSON.parse(store["devon-outbox"]).length===1,"page deep legit kept quar dropped");
 // noidleft: done no-id cleared, missing no-id retained once
 store["devon-outbox"]=JSON.stringify([{a:1},{b:2}]);store["devon-outbox-pending"]="[]";
 _fetchRes={results:[{status:"done"},null]};await flushOutboxPage();
 assert(store["devon-outbox"]==='[{"b":2}]',"noidleft done cleared "+store["devon-outbox"]);
 _fetchRes={results:[{status:"done"}]};await flushOutboxPage();
 assert(store["devon-outbox"]==="[]","noidleft second done clears");
 // quar main + legit pending same-id missing: legit retained (main-owns ser)
 store["devon-outbox"]='[{"op_id":"dup","v":'+deepStr+'}]';
 store["devon-outbox-pending"]=JSON.stringify([{op_id:"dup"}]);
 _fetchRes={results:[]};await flushOutboxPage();
 assert(store["devon-outbox"]==="[]"&&store["devon-outbox-pending"]==='[{"op_id":"dup"}]',"quar main legit pend retained "+store["devon-outbox-pending"]);
 console.log("web41 ok")})().catch(e=>{console.error(e);process.exit(1)})
"""
  with tempfile.NamedTemporaryFile("w",suffix=".js",delete=False) as _f:_f.write(js);_p=_f.name
  r=subprocess.run([node,_p],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr+r.stdout);self.assertIn("web41 ok",r.stdout)
if __name__=="__main__":unittest.main()
