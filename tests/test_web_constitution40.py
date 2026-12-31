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
class Web40(unittest.TestCase):
 def test_strings(self):
  self.assertIn("guardhold+okonly+idtype+canonsafe+bkcum100-v40",SRC)
  self.assertIn("outboxblocked3",SRC)  # sentinel3 fallback
  self.assertIn("guardhold: no guard put lands",SRC)
  self.assertIn("okonly: fam=intent never trusted",SRC)
  self.assertIn("canonsafe",SRC)
  self.assertIn("bkcum100",SRC)
  self.assertIn("idtype",SRC)
  self.assertIn("deadline recheck",SRC)
  self.assertIn("noid-canon",SRC)
  self.assertIn("dup append at cap: no phantom drop",SRC)
  self.assertIn("outboxblocked2",SRC)  # sentinel-put fallback
  self.assertIn("blocked get",SRC)  # get-fail fail closed
  self.assertIn("deadline-aware last-40s",SRC)
  self.assertIn("drop counted only after write lands",SRC)
  self.assertIn("const C='devon-v99';",SRC)
  self.assertIn("_heldAccum>=(_now>_deadline-40000?10000:100000)",SRC)  # cumulative rotating-held cap
  self.assertIn("Math.min(_now-_heldLast,30000)",SRC)  # gap>5s accumulates
  self.assertIn("invisible held must not refresh cap",SRC)
  self.assertIn("capped holder must not refresh cap",SRC)
  self.assertIn("string retention by per-store multiset",SRC)
  self.assertIn("outboxblocked",SRC)  # quadruple-fail sentinel
  self.assertIn("never POST possibly-cross ops",SRC)
  self.assertIn("_outboxDropped",SRC)  # cap-50 drop surfaced
  self.assertIn("oldest dropped at queue cap",SRC)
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
function paintOffline(){}
let _fetchRes={results:[]};
async function fetchJsonTimeout(){return _fetchRes}
function toast(){}function add(){}
const _msgs=[];const _w={postMessage:d=>_msgs.push(d)};
async function swReady(){return{active:_w}}
"""+SHELLGEN[k:m]+SHELLGEN[n:o]+SHELLGEN[o:q]+sw+"""
(async()=>{
 const assert=(c,msg)=>{if(!c)throw new Error(msg)};
 // string multiset: [aa,aa] done+missing retains exactly one
 store["devon-outbox"]=JSON.stringify(["aa","aa"]);
 store["devon-outbox-pending"]="[]";
 _fetchRes={results:[{status:"done"},null]};
 await flushOutboxPage();
 assert(store["devon-outbox"]==='["aa"]',"multiset keeps one "+store["devon-outbox"]);
 // cross-store strings: main aa done, pending aa missing -> pending keeps one, main empty
 store["devon-outbox"]=JSON.stringify(["aa"]);
 store["devon-outbox-pending"]=JSON.stringify(["aa"]);
 _fetchRes={results:[{status:"done"},null]};
 await flushOutboxPage();
 assert(store["devon-outbox"]==="[]","main string done cleared "+store["devon-outbox"]);
 assert(store["devon-outbox-pending"]==='["aa"]',"pending string retained "+store["devon-outbox-pending"]);
 // cap-50 drop counted
 store["devon-outbox"]=JSON.stringify(Array.from({length:50},(_,i)=>({op_id:"m"+i})));
 store["devon-outbox-pending"]="[]";
 await queueOp({op_id:"new",kind:"chat",text:"hi"});
 assert(_outboxDropped===1,"drop counted "+_outboxDropped);
 assert(JSON.parse(store["devon-outbox"]).length===50,"cap held");
 // SW blocked sentinel: flush preserves, never POSTs
 _idbStore.session="B";_idbStore.outbox=[{op_id:"a-secret"}];
 _idbStore.outboxblocked="1";
 let _posted=0;global.fetch=async()=>{_posted++;return{ok:true,json:async()=>({results:[]})}};
 let _threw=false;try{await flushOutbox()}catch(e){_threw=true}
 assert(_threw&&_posted===0,"blocked flush no POST");
 assert(Array.isArray(_idbStore.outbox)&&_idbStore.outbox.length===1,"pendkeep blocked flush preserves");
 assert(_idbStore.outboxblocked,"pendkeep sentinel preserved");
 // SW retention dedupe: dup op_id missing results retained once
 delete _idbStore.switchseq;delete _idbStore.switchsession;delete _idbStore.switchapplied;
 {let _wp2;_handlers.message({data:{type:"switch",session:"B",outbox:[{op_id:"y"},{op_id:"y"}],seq:Date.now()*1000},source:{postMessage:()=>{}},waitUntil:p=>_wp2=p});await _wp2} // contentauth legit-establish dup box
 global.fetch=async()=>({ok:true,json:async()=>({results:[]})});
 try{await flushOutbox()}catch(e){}
 assert(_idbStore.outbox.length===1,"sw dup retained once "+JSON.stringify(_idbStore.outbox));

 // stale sentinel spent by successful switch: legit ops survive flush
 _idbStore.session="A";_idbStore.outbox=[{op_id:"a-old"}];_idbStore.outboxblocked="1";
 delete _idbStore.switchseq;delete _idbStore.switchsession;delete _idbStore.switchapplied;
 let _ack=0,_wp;_handlers.message({data:{type:"switch",session:"B",
  outbox:[{op_id:"b-legit"}],seq:Date.now()*1000},
  source:{postMessage:()=>_ack++},waitUntil:p=>_wp=p});await _wp;
 assert(_ack===1,"switch acked "+_ack);
 assert(!_idbStore.outboxblocked,"sentinel spent on switch");
 let _posted2=null;global.fetch=async(u,o)=>{_posted2=JSON.parse(o.body);
  return{ok:true,json:async()=>({results:[{status:"done"}]})}};
 await flushOutbox();
 assert(_posted2&&_posted2.ops[0].op_id==="b-legit","legit op flushed "+JSON.stringify(_posted2));
 // blocked-get failure: flush fail-closed, no POST
 _idbStore.outbox=[{op_id:"x"}];_idbStore.session="B";global._failGet="outboxblocked";
 let _p3=0;global.fetch=async()=>{_p3++;return{ok:true,json:async()=>({results:[]})}};
 let _t3=false;try{await flushOutbox()}catch(e){_t3=true}
 assert(_t3&&_p3===0,"blocked-get no POST");
 assert(_idbStore.outbox.length===0,"flushget transient blocked-get retried crafted mismatch-cleared");
 // drop count exact: quota failure does not count main drop
 const _d0=_outboxDropped;
 store["devon-outbox"]=JSON.stringify(Array.from({length:50},(_,i)=>({op_id:"q"+i})));
 store["devon-outbox-pending"]="[]";
 const _origSet=localStorage.setItem;
 localStorage.setItem=(k,v)=>{if(k==="devon-outbox")throw new Error("quota");store[k]=v};
 await queueOp({op_id:"quota-new",kind:"chat",text:"hi"});
 localStorage.setItem=_origSet;
 assert(_outboxDropped===_d0,"quota no phantom drop "+_outboxDropped+" vs "+_d0);
 // pending cap drop counted
 store["devon-outbox-pending"]=JSON.stringify(Array.from({length:50},(_,i)=>({op_id:"p"+i})));
 outboxAppendPending({op_id:"p-new"});
 assert(_outboxDropped===_d0+1,"pending drop counted "+_outboxDropped);

 // sentinel3: flush preserves, never POSTs
 _idbStore.session="B";_idbStore.outbox=[{op_id:"c-secret"}];_idbStore.outboxblocked3="1";
 let _p4=0;global.fetch=async()=>{_p4++;return{ok:true,json:async()=>({results:[]})}};
 let _t4=false;try{await flushOutbox()}catch(e){_t4=true}
 assert(_t4&&_p4===0&&_idbStore.outbox.length===1&&_idbStore.outboxblocked3,"pendkeep sentinel3 flush preserves");
 // SW no-id canonical dedupe key-order + non-object
 delete _idbStore.switchseq;delete _idbStore.switchsession;delete _idbStore.switchapplied;
 {let _wp3;_handlers.message({data:{type:"switch",session:"B",outbox:[{a:1,b:2},{b:2,a:1},7,7],seq:Date.now()*1000},source:{postMessage:()=>{}},waitUntil:p=>_wp3=p});await _wp3} // contentauth legit-establish
 global.fetch=async()=>({ok:true,json:async()=>({results:[]})});
 try{await flushOutbox()}catch(e){}
 assert(_idbStore.outbox.length===2,"sw noid canon dedupe "+JSON.stringify(_idbStore.outbox));
 // page no-id dedupe on retention write-back
 store["devon-outbox"]=JSON.stringify([{a:1,b:2},{b:2,a:1}]);
 store["devon-outbox-pending"]="[]";_fetchRes={results:[]};
 await flushOutboxPage();
 assert(JSON.parse(store["devon-outbox"]).length===1,"page noid canon dedupe "+store["devon-outbox"]);
 // pending dup at cap: no phantom drop
 const _d1=_outboxDropped;
 store["devon-outbox-pending"]=JSON.stringify(Array.from({length:50},(_,i)=>({op_id:"p"+i})));
 outboxAppendPending({op_id:"p0"});
 assert(_outboxDropped===_d1,"dup cap no phantom drop");
 // outbox leg guard: sentinel spent after leg, ops land; session leg flips without wipe
 _idbStore.session="A";_idbStore.outbox=[{op_id:"a-old"}];
 delete _idbStore.switchseq;delete _idbStore.switchsession;delete _idbStore.switchapplied;
 delete _idbStore.outboxblocked;delete _idbStore.outboxblocked2;delete _idbStore.outboxblocked3;
 const _seq=Date.now()*1000;let _w1,_w2;
 _handlers.message({data:{type:"outbox",session:"B",outbox:[{op_id:"b-legit"}],seq:_seq},source:{postMessage:()=>{}},waitUntil:p=>_w1=p});await _w1;
 assert(_idbStore.outbox[0].op_id==="b-legit"&&_idbStore.outboxblocked,"guardhold kept "+JSON.stringify(_idbStore));
 _handlers.message({data:{type:"session",session:"B",seq:_seq},source:{postMessage:()=>{}},waitUntil:p=>_w2=p});await _w2;
 assert(_idbStore.session==="B"&&_idbStore.outbox[0].op_id==="b-legit","session leg no wipe "+JSON.stringify(_idbStore));

 // SW duplicate strings retained both (multiset, canon non-strings only)
 delete _idbStore.switchseq;delete _idbStore.switchsession;delete _idbStore.switchapplied;
 {let _wp3;_handlers.message({data:{type:"switch",session:"B",outbox:["aa","aa"],seq:Date.now()*1000},source:{postMessage:()=>{}},waitUntil:p=>_wp3=p});await _wp3} // contentauth legit-establish
 global.fetch=async()=>({ok:true,json:async()=>({results:[]})});
 try{await flushOutbox()}catch(e){}
 assert(_idbStore.outbox.length===2,"sw dup strings kept "+JSON.stringify(_idbStore.outbox));

 // guardhold between-legs: flush preserves, never POSTs A/b-legit; switch recovers
 _idbStore.session="A";_idbStore.outbox=[{op_id:"a-old"}];
 delete _idbStore.switchseq;delete _idbStore.switchsession;delete _idbStore.switchapplied;
 delete _idbStore.outboxblocked;delete _idbStore.outboxblocked2;delete _idbStore.outboxblocked3;
 const _seq2=Date.now()*1000;let _wa,_wb,_wc;
 _handlers.message({data:{type:"outbox",session:"B",outbox:[{op_id:"b-legit"}],seq:_seq2},source:{postMessage:()=>{}},waitUntil:p=>_wa=p});await _wa;
 assert(_idbStore.outboxblocked,"guard held between legs");
 let _pb=0;global.fetch=async()=>{_pb++;return{ok:true,json:async()=>({results:[]})}};
 let _tb=false;try{await flushOutbox()}catch(e){_tb=true}
 assert(_tb&&_pb===0&&_idbStore.outbox.length===1,"pendkeep between-legs flush preserves no cross");
 _handlers.message({data:{type:"session",session:"B",seq:_seq2},source:{postMessage:()=>{}},waitUntil:p=>_wb=p});await _wb;
 _handlers.message({data:{type:"switch",session:"B",outbox:[{op_id:"b-legit"}],seq:_seq2},source:{postMessage:()=>{}},waitUntil:p=>_wc=p});await _wc;
 assert(_idbStore.session==="B"&&_idbStore.outbox[0].op_id==="b-legit"&&!_idbStore.outboxblocked,"switch recovers after between-legs wipe");
 // triple guard puts fail: no snapshot write; session leg clears old, flips, no cross
 _idbStore.session="A";_idbStore.outbox=[{op_id:"a-secret"}];
 delete _idbStore.switchseq;delete _idbStore.switchsession;delete _idbStore.switchapplied;
 global._failPuts=new Set(["outboxblocked","outboxblocked2","outboxblocked3"]);
 const _seq3=Date.now()*1000+10;let _wd,_we;
 _handlers.message({data:{type:"outbox",session:"B",outbox:[{op_id:"b-legit"}],seq:_seq3},source:{postMessage:()=>{}},waitUntil:p=>_wd=p});await _wd;
 global._failPuts=null;
 assert(!_idbStore.outbox.some(m=>m.op_id==="b-legit"),"triple-put-fail no snapshot "+JSON.stringify(_idbStore.outbox));
 _handlers.message({data:{type:"session",session:"B",seq:_seq3},source:{postMessage:()=>{}},waitUntil:p=>_we=p});await _we;
 assert(_idbStore.session==="B"&&_idbStore.outbox.length===0,"okonly session clears+flips "+JSON.stringify(_idbStore));
 // idtype SW: op_id 5 vs "5" vs j:<canon> all retained; deep canon no wedge
 let _deep={};let _cur=_deep;for(let i=0;i<20000;i++){_cur.n={};_cur=_cur.n}
 delete _idbStore.switchseq;delete _idbStore.switchsession;delete _idbStore.switchapplied;
 {let _wp3;_handlers.message({data:{type:"switch",session:"B",outbox:[{op_id:5},{op_id:"5"},{op_id:'j:{"a":number:1}'},{a:1},_deep,_deep],seq:Date.now()*1000},source:{postMessage:()=>{}},waitUntil:p=>_wp3=p});await _wp3} // contentauth legit-establish
 global.fetch=async()=>({ok:true,json:async()=>({results:[]})});
 try{await flushOutbox()}catch(e){}
 assert(_idbStore.outbox.length===4,"sw idtype retained, deep quarantined "+_idbStore.outbox.length); // opquar web41
 // idtype page: 5 vs "5" both survive retention
 store["devon-outbox"]=JSON.stringify([{op_id:5},{op_id:"5"}]);
 store["devon-outbox-pending"]="[]";_fetchRes={results:[]};
 await flushOutboxPage();
 assert(JSON.parse(store["devon-outbox"]).length===2,"page idtype "+store["devon-outbox"]);
 // same-session ok spends guard: flush POSTs legit, no wipe
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b-old"}];
 delete _idbStore.switchseq;delete _idbStore.switchsession;delete _idbStore.switchapplied;
 delete _idbStore.outboxblocked;delete _idbStore.outboxblocked2;delete _idbStore.outboxblocked3;
 const _seq4=Date.now()*1000+20;let _wf,_wg;
 _handlers.message({data:{type:"outbox",session:"B",outbox:[{op_id:"b-legit"}],seq:_seq4},source:{postMessage:()=>{}},waitUntil:p=>_wf=p});await _wf;
 _handlers.message({data:{type:"session",session:"B",seq:_seq4},source:{postMessage:()=>{}},waitUntil:p=>_wg=p});await _wg;
 assert(!_idbStore.outboxblocked&&_idbStore.outbox[0].op_id==="b-legit","same-session ok spends guard");
 console.log("web40 ok")})().catch(e=>{console.error(e);process.exit(1)})"""
  with tempfile.NamedTemporaryFile("w",suffix=".js",delete=False) as _f:_f.write(js);_p=_f.name
  r=subprocess.run([node,_p],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr+r.stdout);self.assertIn("web40 ok",r.stdout)
if __name__=="__main__":unittest.main()
