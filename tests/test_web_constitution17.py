import os,shutil,subprocess,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1";os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
SRC=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"app.py")).read()
# real21: SRC pins assert strings in the served shell/SW; real13
# factored those into _cap13e-generated joins, so resolve them.
try:
 import ast as _ast,re as _re
 _t=_ast.parse(SRC);_k=[n for n in _t.body if (isinstance(n,_ast.FunctionDef) and n.name=='_cap13e') or (isinstance(n,_ast.Assign) and isinstance(n.targets[0],_ast.Name) and (n.targets[0].id in ('SW_JS','_HTML_SHELL','_CAP16','_CAP17','_N','_F','_T') or _re.match(r'_CAP13_\d+$',n.targets[0].id)))]
 _ns={};exec(compile(_ast.Module(body=_k,type_ignores=[]),'app','exec'),_ns);SRC=SRC+'\n'+_ns.get('_HTML_SHELL','')+'\n'+_ns.get('SW_JS','');SWGEN=_ns.get('SW_JS','');SHELLGEN=_ns.get('_HTML_SHELL','')
except Exception:
 SWGEN='';SHELLGEN=''
class Web17(unittest.TestCase):
 def test_scope_id_server(self):
  g=app.personal_state();g2=app.personal_state(session=g["session"])
  self.assertEqual(len(g["scope_id"]),32);self.assertEqual(g["scope_id"],g2["scope_id"])
  self.assertNotEqual(g["scope_id"],g["home_id"])
  other=app.personal_state()
  self.assertNotEqual(g["scope_id"],other["scope_id"])
 def test_acctrel_scope_id_node(self):
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
  lines=[l for l in app.HTML.splitlines() if l.startswith("const acctRel=")]
  js='let account=null,sid="s1",_homeId="",_scope="guest",_scopeId="B";\n'+"\n".join(lines)+"""
const assert=require("assert");
// guestA->guestB same category+sid, empty home0: scope-id catches it
assert.strictEqual(acctRel(null,"s1","","guest","A"),"changed");
assert.strictEqual(acctRel(null,"s1","","guest","B"),"same");
// known scope-id -> unknown now = changed
_scopeId="";assert.strictEqual(acctRel(null,"s1","","guest","A"),"changed");
// legacy no scopeId0 path unchanged
_scopeId="B";assert.strictEqual(acctRel(null,"s1","","guest"),"same");
assert.strictEqual(acctRel(null,"s2","","guest"),"changed");
console.log("ok17");"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr);self.assertIn("ok17",r.stdout)
 def test_partial_render_identity_preserved(self):
  self.assertEqual(SHELLGEN.count('if("account"in st)account=st.account||null;'),2)
  self.assertEqual(SHELLGEN.count('if("scope_id"in st)_scopeId=st.scope_id||"";'),2)
  self.assertNotIn('account=st.account||null;_homeId=',SRC)
  self.assertEqual(SHELLGEN.count("scopeId0=_scopeId;"),2)
  self.assertEqual(SHELLGEN.count("acctRel(name0,sid0,home0,scope0,scopeId0)"),4)
 def test_health_warning_truth(self):
  self.assertIn("scope-id+partial-render-identity+receipt-warning-truth-v17",SRC)
  self.assertIn("receipt_key_ephemeral_signed_artifacts",SRC)
  self.assertIn("receipt_and_identity_key_ephemeral",SRC)
  self.assertNotIn('"receipt_key_ephemeral")',SRC)
  app.personal_state()  # mints+persist home_key
  pf=app.video_preflight()
  self.assertTrue(pf["identity_key_persisted"])
  # unwritable HOME_FILE: ephemeral fallback must read not-persisted
  old_file,old_cache=app.HOME_FILE,app._HOME_KEY_CACHE
  try:
   app.HOME_FILE="/proc/definitely-not-writable/devon.json"
   app._HOME_KEY_CACHE=None
   pf=app.video_preflight()
   self.assertFalse(pf["identity_key_persisted"])
   self.assertIn("receipt_and_identity_key_ephemeral",pf["warnings"])
  finally:
   app.HOME_FILE,app._HOME_KEY_CACHE=old_file,old_cache
if __name__=="__main__":unittest.main()
