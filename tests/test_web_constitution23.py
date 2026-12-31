import json,os,shutil,subprocess,sys,tempfile,time,unittest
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
class Web23(unittest.TestCase):
 def test_sunset_multisidecar_and_prune_gate(self):
  old=app._LEGACY_SIG_CUTOFF
  d=tempfile.mkdtemp();app.HOME_FILE=os.path.join(d,"home.json")
  try:
   app._LEGACY_SIG_CUTOFF=time.time()-10
   # primary sidecar path blocked by a directory: others still record
   os.mkdir(app.HOME_FILE+".sunset")
   app.save_home({"scopes":{},"legacy_sig_migrated":{"ab"*32:1.0}})
   self.assertTrue(os.path.exists(app.HOME_FILE+".bak.sunset"))
   self.assertTrue(os.path.exists(os.path.join(d,".home.json.legacy-sunset")))
   with open(app.HOME_FILE,"w") as f: json.dump({"scopes":{}},f)
   app._LEGACY_SIG_CUTOFF=time.time()+999999
   self.assertEqual(app.load_home().get("legacy_sig_sunset"),1)
   # all sidecars blocked: tombstones kept (prune only on durable sidecar)
   d2=tempfile.mkdtemp();app.HOME_FILE=os.path.join(d2,"home.json")
   k2="ab"*32
   for pth in app._sunset_paths(k2):
    try: os.mkdir(pth)
    except OSError: pass
   app._LEGACY_SIG_CUTOFF=time.time()-10
   app.save_home({"scopes":{},"home_key":k2,"legacy_sig_migrated":{"cd"*32:1.0}})
   self.assertIn("legacy_sig_migrated",app.load_home())
   d3=tempfile.mkdtemp();app.HOME_FILE=os.path.join(d3,"home.json")
   k3="cd"*32
   for pth in app._sunset_paths(k3)[1:]:
    try: os.mkdir(pth)
    except OSError: pass
   app.save_home({"scopes":{},"home_key":k3,"legacy_sig_migrated":{"ef"*32:1.0}})
   self.assertIn("legacy_sig_migrated",app.load_home())
  finally:app._LEGACY_SIG_CUTOFF=old
 def test_cache_v23_node(self):
  node=shutil.which("node")
  if not node: self.skipTest("node unavailable")
  i=SHELLGEN.index("function cacheBind");j=SHELLGEN.index("async function queueOp")
  js=SHELLGEN[i:j]+"""
let sid="auth-token-aaa";const store={};
global.localStorage={getItem:k=>store[k]||null,setItem:(k,v)=>store[k]=v,removeItem:k=>delete store[k]};_cacheBkMem="bk";
const e=Date.now()+60000;
const put=(w,t)=>{store["devon-state-cache"]=JSON.stringify({v:26,exp:e,bind:cacheBind(sid),mac:cacheMac(sid,"bk",e,w,t,[],[]),wallet:w,tasks:t,notes:[],facts:[]})};
put(7,[{text:"x"}]);console.assert(cachedState().wallet===7,"v23 ok");
put(2e9,[]);console.assert(cachedState()===null,"wallet sanity refused");
put(7,[{text:"y".repeat(501)}]);console.assert(cachedState()===null,"oversize task refused");
put(7,Array.from({length:51},()=>({text:"x"})));console.assert(cachedState()===null,"count cap refused");
// failed-write clear: foreign live cache kept, own/corrupt cleared
store["devon-state-cache"]=JSON.stringify({v:26,exp:e,bind:cacheBind("other"),wallet:1});
cacheClearOwn(sid);console.assert("devon-state-cache" in store,"foreign kept on clear-own");
store["devon-state-cache"]="{corrupt";cacheClearOwn(sid);
console.assert(!("devon-state-cache" in store),"corrupt cleared");
put(7,[{text:"x",done:"false"}]);console.assert(cachedState()===null,"done type refused");
store["devon-state-cache"]=JSON.stringify({v:26,exp:String(e),bind:cacheBind(sid),mac:cacheMac(sid,"bk",String(e),7,[],[],[]),wallet:7,tasks:[],notes:[],facts:[]});
console.assert(cachedState()===null,"string exp refused");
store["devon-state-cache"]="{}";cacheClearOwn(sid);
console.assert(!("devon-state-cache" in store),"never-live cleared");
store["devon-state-cache"]=JSON.stringify({v:26,exp:Date.now()-1000,bind:cacheBind("other"),wallet:1,tasks:[],notes:[],facts:[]});
console.assert(cachedState()===null&&("devon-state-cache" in store),"expired foreign grace kept");
console.log("cache-v23 ok")"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("cache-v23 ok",r.stdout)
 def test_switch_intent_and_sw_seq(self):
  self.assertIn('localStorage.getItem("devon-sw-intent")',SRC)
  self.assertIn("if(_cur&&_cur.t>_t&&_cur.t-_t<=10000000",SRC)
  self.assertIn("else if(_ls!==null)return;",SRC)
  self.assertIn("d.seq>_now+10000000",SRC)
  self.assertIn("d.seq<_ls",SRC)
  self.assertIn("const C='devon-v99';",SRC)
 def test_health_v23(self):
  self.assertIn("sunset-multisidecar+cache-sanity+switch-intent-v23",SRC)
  self.assertIn("cacheClearOwn(_cs)",SRC)
  self.assertIn('navigator.locks.request("devon-cache",_del)',SRC)
if __name__=="__main__":unittest.main()
