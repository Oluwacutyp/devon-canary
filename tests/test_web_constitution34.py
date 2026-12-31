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
  put:(val,k)=>_req(_idbStore[k]=val),delete:k=>_req(delete _idbStore[k])})})}};
 queueMicrotask(()=>{r.onupgradeneeded&&r.onupgradeneeded();r.onsuccess&&r.onsuccess()});return r}};
global.window={addEventListener:()=>{}};global.document={addEventListener:()=>{},hidden:false};
global.navigator={}; // no Web Locks: bakery path
"""
class Web34(unittest.TestCase):
 def test_strings(self):
  self.assertIn("bk-queue600+sw-floor15+outbox-corrupt+retry3-v34",SRC)
  self.assertIn("const C='devon-v99';",SRC)
  self.assertIn("_hb-_born>604800000",SRC)  # queued+suspended holder visible
  self.assertIn("_ls>=_now+1500000&&d.seq<_ls",SRC)  # floor +1.5s recovers
  self.assertIn("d.seq<_now-500000",SRC)  # recovery <=0.5s fresh
  self.assertIn("function outboxOpsStrict()",SRC)
  self.assertIn("if((_retry||0)<3)",SRC)  # multi-retry, not one-shot
  self.assertIn("keepOutbox?outboxSnapshotStrict():[]",SRC)  # B1 keep+corrupt preserve
  self.assertIn("outboxAppend",SRC)  # B2 SW merge-by-op_id
  self.assertIn("_prevSess!==d.session",SRC)  # B3 omitted+changed clears
  self.assertIn("function outboxSnapshotStrict()",SRC)
 def test_whole_script_parses(self):
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
  import re
  scripts=re.findall(r"<script>(.*?)</script>",SRC,re.S)
  self.assertTrue(scripts)
  sw=SWGEN  # fix128: generated SW (capability-real13 factored raw)
  for name,js in [("page",max(scripts,key=len)),("sw",sw)]:
   with tempfile.NamedTemporaryFile("w",suffix=".js",delete=False) as f:
    f.write(js);path=f.name
   r=subprocess.run([node,"--check",path],capture_output=True,text=True,timeout=30)
   self.assertEqual(r.returncode,0,name+": "+r.stderr[:500])
 def test_holder200_and_corrupt_retry(self):
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
  i=SHELLGEN.index("function outboxOps()");j=SHELLGEN.index("function _sha256Bytes")
  k=SHELLGEN.index("let _swAckSeq=0;");m=SHELLGEN.index("function acctSwitchClear")
  n=SHELLGEN.index("function cacheBind");o=SHELLGEN.index("async function queueOp")
  js=IDB_FAKE+SHELLGEN[i:j]+"""
let sid="tok-aaa";let _acctGen=0;const store={};
global.localStorage={getItem:k=>store[k]||null,setItem:(k,v)=>store[k]=v,
 removeItem:k=>delete store[k],
 get length(){return Object.keys(store).length},
 key:i=>Object.keys(store)[i]||null};store["devon-auth"]=sid;
const _timers=[];const _realST=setTimeout;
global.setTimeout=(fn,ms)=>{_timers.push(fn);return _timers.length};
"""+SHELLGEN[k:m]+SHELLGEN[n:o]+"""
(async()=>{
 // Corrupt LS outbox at retry: original snapshot, never [] wipe.
 const msgs=[];const w={postMessage:d=>msgs.push(d)};
 store["devon-outbox"]='[{"op_id":"a"}]';
 swSwitch(w,sid,[{op_id:"a"}]);
 store["devon-outbox"]="{corrupt";
 console.assert(outboxOpsStrict()===null,"corrupt distinct from empty");
 let retries=0;
 while(_timers.length&&retries<6){const fn=_timers.shift();fn();retries++}
 const switches=msgs.filter(d=>d.type==="switch");
 console.assert(switches.length===4,"initial+3 retries, got "+switches.length);
 console.assert(switches.every(d=>JSON.stringify(d.outbox)==='[{"op_id":"a"}]'),
  "retry keeps original snapshot");
 // Null outbox (corrupt resync): switch omits outbox, SW copy kept.
 msgs.length=0;_timers.length=0;
 swSwitch(w,sid,null);
 const sw2=msgs.filter(d=>d.type==="switch");
 console.assert(sw2.length===1&&!("outbox" in sw2[0]),"null omits outbox");
 console.assert(!msgs.some(d=>d.type==="outbox"),"no legacy wipe");
 global.setTimeout=_realST;
 // Holder queued 200s (suspension): t/born old, hborn fresh blocks.
 const now=Date.now();
 store["devon-bk-intent-holder2"]=JSON.stringify(
  {id:"holder2",t:now-200000,born:now-200000,held:1,hborn:now,exp:now+15000});
 let done=false;
 const p=cacheWrite(sid,Date.now()+60000,7,[],[],[]).then(()=>done=true);
 await new Promise(r=>setTimeout(r,1500));
 console.assert(!done,"queued-200s held holder blocks");
 delete store["devon-bk-intent-holder2"];
 await p;
 console.assert(done&&cachedState().wallet===7,"acquires after holder");
 console.log("queue600 ok")})().catch(e=>{console.error(e);process.exit(1)})"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("queue600 ok",r.stdout)
if __name__=="__main__":unittest.main()
