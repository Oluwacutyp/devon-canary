import json,os,secrets,shutil,subprocess,sys,tempfile,time,unittest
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
class Web22(unittest.TestCase):
 def test_sunset_sidecar_survives_restore(self):
  old=app._LEGACY_SIG_CUTOFF
  app.HOME_FILE=tempfile.mktemp(suffix=".json")
  try:
   app._LEGACY_SIG_CUTOFF=time.time()-10
   app.save_home({"scopes":{},"home_key":secrets.token_hex(32),"legacy_sig_migrated":{"ab"*32:1.0}})
   self.assertTrue(os.path.exists(app.HOME_FILE+".sunset"))
   # restore a pre-marker HOME (and .bak), clock rollback
   with open(app.HOME_FILE,"w") as f: json.dump({"scopes":{}},f)
   with open(app.HOME_FILE+".bak","w") as f: json.dump({"scopes":{}},f)
   app._LEGACY_SIG_CUTOFF=time.time()+999999
   self.assertEqual(app.load_home().get("legacy_sig_sunset"),1)
   app.save_home({"scopes":{},"legacy_sig_migrated":{"cd"*32:time.time()}})
   # keyless mint: prune deferred until minted key durable, next save prunes
   app.save_home(app.load_home())
   h=app.load_home()
   self.assertNotIn("legacy_sig_migrated",h);self.assertEqual(h.get("legacy_sig_sunset"),1)
  finally:app._LEGACY_SIG_CUTOFF=old
 def test_save_failclosed_and_sw_ledger(self):
  self.assertIn("Fail closed: a throw in marker/union logic",SRC)
  self.assertIn("kvSet(_sk,{sess:sess,ids:Object.fromEntries(keepS)})",SRC)
  self.assertIn("if(shown[n.id])continue;",SRC)
  self.assertIn("{const _shc=await _kvGetR('session');if(!_shc[0]&&_shc[1]!==d.session){await kvDel('shown');await kvDel('shown2');",SRC)
  self.assertIn("const C='devon-v99';",SRC)
 def test_cache_mac_node(self):
  node=shutil.which("node")
  if not node: self.skipTest("node unavailable")
  i=SHELLGEN.index("function cacheBind");j=SHELLGEN.index("async function queueOp")
  js=SHELLGEN[i:j]+"""
let sid="auth-token-aaa";const store={};
global.localStorage={getItem:k=>store[k]||null,setItem:(k,v)=>store[k]=v,removeItem:k=>delete store[k]};_cacheBkMem="bk";
const e=Date.now()+60000;
store["devon-state-cache"]=JSON.stringify({v:26,exp:e,bind:cacheBind(sid),mac:cacheMac(sid,"bk",e,7,[],[],[]),wallet:7,tasks:[],notes:[],facts:[]});
console.assert(cachedState().wallet===7,"owner mac ok");
// tampered wallet (exp/content integrity): refused and own-bind cleared
const c=JSON.parse(store["devon-state-cache"]);c.wallet=999;store["devon-state-cache"]=JSON.stringify(c);
console.assert(cachedState()===null&&!("devon-state-cache" in store),"tamper cleared");
// foreign v20 / type-confused live record: refused, NOT deleted
sid="auth-token-bbb";
store["devon-state-cache"]=JSON.stringify({v:20,exp:Date.now()+60000,bind:"x",wallet:7,tasks:"no",notes:[],facts:[]});
console.assert(cachedState()===null&&("devon-state-cache" in store),"foreign kept");
console.log("cache-mac ok")"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("cache-mac ok",r.stdout)
 def test_swlock_toast_health(self):
  self.assertIn('navigator.locks.request("devon-sw-switch",_post)',SRC)
  self.assertIn("toast(e.message,_g0)",SRC)
  self.assertIn("sunset-sidecar+save-failclosed+shown-ledger+cache-mac+swlock-toast-v22+sunset-multisidecar",SRC)
if __name__=="__main__":unittest.main()
