import os,re,shutil,subprocess,tempfile,unittest
os.environ["DEVON_MOCK"]="1";os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
SRC=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"app.py")).read()
# real21: SRC pins assert strings in the served shell/SW; real13
# factored those into _cap13e-generated joins, so resolve them.
try:
 import ast as _ast,re as _re
 _t=_ast.parse(SRC);_k=[n for n in _t.body if (isinstance(n,_ast.FunctionDef) and n.name=='_cap13e') or (isinstance(n,_ast.Assign) and isinstance(n.targets[0],_ast.Name) and (n.targets[0].id in ('SW_JS','_HTML_SHELL','_CAP16','_CAP17','_N','_F','_T') or _re.match(r'_CAP13_\d+$',n.targets[0].id)))]
 _ns={};exec(compile(_ast.Module(body=_k,type_ignores=[]),'app','exec'),_ns);SRC=SRC+'\n'+_ns.get('_HTML_SHELL','')+'\n'+_ns.get('SW_JS','')
except Exception:
 pass
IDB_FAKE="""
const _idbStore={};
function _req(v){const q={result:v};queueMicrotask(()=>q.onsuccess&&q.onsuccess());return q}
global.indexedDB={open:(name,v)=>{const r={result:{createObjectStore:()=>{},
 transaction:(s,mode)=>({objectStore:()=>({get:k=>_req(_idbStore[k]),
  put:(val,k)=>{if(global._failPut===k){global._failPut=null;const q={};queueMicrotask(()=>q.onerror&&q.onerror());return q}return _req(_idbStore[k]=val)},delete:k=>_req(delete _idbStore[k])})})}};
 queueMicrotask(()=>{r.onupgradeneeded&&r.onupgradeneeded();r.onsuccess&&r.onsuccess()});return r}};
const _handlers={};
global.self={addEventListener:(t,f)=>_handlers[t]=f,registration:{showNotification:async()=>{}},
 clients:{matchAll:async()=>[]},skipWaiting:()=>{}};
global.caches={open:async()=>({addAll:async()=>{},put:async()=>{}}),keys:async()=>[],
 delete:async()=>true,match:async()=>null};
let _posts=[];
global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
 return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(()=>({status:"done"}))})}};
"""
class Web44(unittest.TestCase):
 def test_strings(self):
  self.assertIn("preserveguard+preflip+staleowner+exoticid-v44",SRC)
  self.assertIn("ownertag+bkheldfirst+nanid+canonid-v43",SRC)
  self.assertIn("preserveguard: preserve-keep writes box back",SRC)
  self.assertIn("preflip append: owner-tagged base kept",SRC)
  self.assertIn("staleowner session-flip clear",SRC)
  self.assertIn("exoticid: symbol/function op_id identity-keyed",SRC)
  self.assertIn("const C='devon-v99';",SRC)
 def test_parse(self):
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
  scripts=re.findall(r"<script>(.*?)</script>",SRC,re.S)
  sw=SRC[SRC.index("const C='devon-v99';"):SRC.index('# --- Per-user Telegram')]
  sw=sw[:sw.rindex('"""')]
  for name,js in [("page",max(scripts,key=len)),("sw",sw)]:
   with tempfile.NamedTemporaryFile("w",suffix=".js",delete=False) as f:
    f.write(js);path=f.name
   r=subprocess.run([node,"--check",path],capture_output=True,text=True,timeout=30)
   self.assertEqual(r.returncode,0,name+": "+r.stderr[:500])
 def test_execution(self):
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
  sw=SRC[SRC.index("const C='devon-v99';"):SRC.index('# --- Per-user Telegram')]
  sw=sw[:sw.rindex('"""')]
  js=IDB_FAKE+sw+"""
(async()=>{
 const assert=(c,m)=>{if(!c)throw new Error(m)};
 const msg=async d=>{let w;_handlers.message({data:d,source:{postMessage:()=>{}},waitUntil:p=>w=p});await w};
 let seq=Date.now()*1000;const nx=()=>seq+=10000;
 const reset=()=>{delete _idbStore.switchseq;delete _idbStore.switchsession;
  delete _idbStore.switchapplied;delete _idbStore.outboxblocked;
  delete _idbStore.outboxblocked2;delete _idbStore.outboxblocked3;_posts=[]};
 const ids=()=>_idbStore.outbox.map(m=>m.op_id);
 // preserveguard+preflip preserve: outbox-leg B (guard on, session A),
 // preserve switch B keeps b1, spends guard, flush POSTs under B
 reset();_idbStore.session="A";_idbStore.outbox=[{op_id:"a-old"}];
 await msg({type:"outbox",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 assert(_idbStore.outboxblocked&&_idbStore.session==="A","leg guard");
 await msg({type:"switch",session:"B",seq:nx()});
 assert(JSON.stringify(ids())==='["b1"]'&&_idbStore.session==="B","preserve keep "+ids());
 assert(!_idbStore.outboxblocked,"preserve spends guard");
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].session==="B"&&_posts[0].ops[0].op_id==="b1","flush b1");
 // preflip append: leg B then append switch B keeps base b1 + b2
 reset();_idbStore.session="A";_idbStore.outbox=[{op_id:"a-old"}];
 await msg({type:"outbox",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:"b2"}],seq:nx()});
 assert(JSON.stringify(ids())==='["b1","b2"]'&&!_idbStore.outboxblocked,"preflip append "+ids());
 // cross preserve wipe: guarded A box, preserve switch B wipes
 reset();_idbStore.session="A";
 await msg({type:"switch",session:"A",outbox:[{op_id:"a1"}],seq:nx()});
 _idbStore.outboxblocked="1";
 await msg({type:"switch",session:"B",seq:nx()});
 assert(_idbStore.outbox.length===0&&_idbStore.session==="B","cross preserve wipe");
 // staleowner: session-flip clear nulls tag; crafted guarded box then
 // append B must drop base (stale B tag would keep x)
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b-old"}];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 await msg({type:"session",session:"C",seq:nx()});
 assert(_idbStore.outbox.length===0&&_idbStore.session==="C","flip clear");
 _idbStore.session="B";_idbStore.outbox=[{op_id:"x"}];_idbStore.outboxblocked="1";
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:"y"}],seq:nx()});
 assert(JSON.stringify(ids())==='["y"]',"stale tag dropped "+ids());
 // exoticid: symbol/function op_id distinct, dup symbol deduped, no throw
 reset();_idbStore.session="B";_idbStore.outbox=[];
 const sym=Symbol("s");const f1=()=>1;const f2=()=>1;
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:sym},{op_id:sym},
  {op_id:f1},{op_id:f2}],seq:nx()});
 assert(_idbStore.outbox.length===3,"exotic ids "+_idbStore.outbox.length);
 // breaker regression: flip-clear put-fail (kvSet resolves 0) delete-clears,
 // session must not flip over b1, same-seq retry flips, zero cross POST
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 global._failPut="outbox";const fs=nx();
 await msg({type:"session",session:"C",seq:fs});
 assert(_idbStore.session==="B"&&(!_idbStore.outbox||_idbStore.outbox.length===0),
  "flip-clear fail no flip "+_idbStore.session);
 await msg({type:"session",session:"C",seq:fs});
 assert(_idbStore.session==="C","flip retry");
 console.log("web44 execution ok");
})().catch(e=>{console.error(e);process.exit(1)});
"""
  with tempfile.NamedTemporaryFile("w",suffix=".js",delete=False) as f:
   f.write(js);path=f.name
  r=subprocess.run([node,path],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr[:1000]+r.stdout[:500])
  self.assertIn("web44 execution ok",r.stdout)
if __name__=="__main__":unittest.main()
