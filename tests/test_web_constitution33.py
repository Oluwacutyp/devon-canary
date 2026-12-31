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
class Web33(unittest.TestCase):
 def test_strings(self):
  self.assertIn("bk-waitcap+sw-floor2s+retry-intent-v33",SRC)
  self.assertIn("const C='devon-v99';",SRC)
  self.assertIn("_now-_seen.seen>45000",SRC)  # waiting presence cap
  self.assertIn("_ls>=_now+1500000&&d.seq<_ls",SRC)  # floor exactly +2s
  self.assertIn("d.seq<_now-500000",SRC)  # recovery <=1s fresh
  self.assertIn("malformed legacy: no honour",SRC)
 def test_held_old_t_and_malformed_legacy(self):
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
  i=SHELLGEN.index("function cacheBind");j=SHELLGEN.index("async function queueOp")
  js=IDB_FAKE+SHELLGEN[i:j]+"""
let sid="tok-aaa";let _acctGen=0;const store={};
global.localStorage={getItem:k=>store[k]||null,setItem:(k,v)=>store[k]=v,
 removeItem:k=>delete store[k],
 get length(){return Object.keys(store).length},
 key:i=>Object.keys(store)[i]||null};store["devon-auth"]=sid;
(async()=>{
 const now=Date.now();
 // Holder who queued 100s: t/born old, hborn fresh. Must block
 // (deep-queue invisibility fixed), not be jumped.
 store["devon-bk-intent-holder1"]=JSON.stringify(
  {id:"holder1",t:now-100000,born:now-100000,held:1,hborn:now,exp:now+15000});
 store["devon-bk-lock"]="{malformed"; // must not throw/DoS
 let done=false;
 const p=cacheWrite(sid,Date.now()+60000,9,[],[],[]).then(()=>done=true);
 await new Promise(r=>setTimeout(r,1500));
 console.assert(!done,"old-t held holder blocks");
 delete store["devon-bk-intent-holder1"];
 await p;
 console.assert(done&&cachedState().wallet===9,"acquires after holder+malformed legacy");
 console.log("waitcap ok")})().catch(e=>{console.error(e);process.exit(1)})"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("waitcap ok",r.stdout)
if __name__=="__main__":unittest.main()
