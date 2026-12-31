import hashlib,hmac,os,sys,tempfile,unittest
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
class Web18(unittest.TestCase):
 def test_identity_key_decoupled_from_receipt(self):
  old=app._RECEIPT_KEY_ENV
  try:
   app._RECEIPT_KEY_ENV="hunter2"
   app.personal_state()  # mints+persist random home_key
   self.assertNotEqual(app._home_key(),b"hunter2")
   owner_home=hmac.new(b"hunter2",b"home-id:owner",hashlib.sha256).hexdigest()[:32]
   owner_scope=hmac.new(b"hunter2",b"scope-id:owner",hashlib.sha256).hexdigest()[:32]
   st=app._state_of(app._blank(),"owner",True)
   self.assertNotEqual(st["home_id"],owner_home)
   self.assertNotEqual(st["scope_id"],owner_scope)
   pf=app.video_preflight()
   self.assertIn("receipt_key_weak_signed_artifacts_oracle",pf["warnings"])
   self.assertFalse(pf["receipt_key_strong"]);self.assertTrue(pf["receipt_key_configured"])
   self.assertTrue(pf["identity_key_persisted"])
   # receipt rotation does not rotate identity
   k1=app._home_key();app._RECEIPT_KEY_ENV="Ab3!xY9z"*5
   self.assertEqual(app._home_key(),k1)
   pf=app.video_preflight()
   self.assertTrue(pf["receipt_key_strong"])
   self.assertNotIn("receipt_key_weak_signed_artifacts_oracle",pf["warnings"])
  finally:
   app._RECEIPT_KEY_ENV=old or ""
 def test_identity_ephemeral_named_even_with_receipt(self):
  old=app._RECEIPT_KEY_ENV
  old_file,old_cache=app.HOME_FILE,app._HOME_KEY_CACHE
  try:
   app._RECEIPT_KEY_ENV="Ab3!xY9z"*5
   app.HOME_FILE="/proc/definitely-not-writable/devon.json";app._HOME_KEY_CACHE=None
   pf=app.video_preflight()
   self.assertFalse(pf["identity_key_persisted"])
   self.assertIn("identity_key_ephemeral",pf["warnings"])
  finally:
   app.HOME_FILE,app._HOME_KEY_CACHE=old_file,old_cache
   app._RECEIPT_KEY_ENV=old or ""
 def test_stale_render_gen_guards(self):
  self.assertIn('_acctGen++;try{localStorage.removeItem("devon-state-cache");cacheBkClear()}catch(e){}acctSwitchClear(prevAcct&&prevAcct===d.username,prevAcct&&prevAcct===d.username,draft0);render(d.state)',SRC)  # recognize (fix24 cacheBkClear respelling)
  self.assertIn('_acctGen++;try{localStorage.removeItem("devon-state-cache");cacheBkClear()}catch(e){}acctSwitchClear(action==="register"||(prevAcct&&prevAcct===d.username),action==="register"||(prevAcct&&prevAcct===d.username),draft0);render(d.state)',SRC)  # auth
  self.assertEqual(SHELLGEN.count("d._genStale=gen0!==_acctGen"),2)  # apiPost+postVoice
  self.assertEqual(SHELLGEN.count("if(!d._genStale)render(d.state)"),3)  # media x3
  self.assertIn('if(d._genStale){note.childNodes[0]',SRC)
  self.assertIn('if(d._genStale){callState("Account changed"',SRC)
  self.assertIn("if(gen0!==_acctGen)return null;",SRC)  # chatsGo
  self.assertIn('_fail("Account changed',SRC)  # send (fix78 respelling: wait.fail->_fail, behaviour preserved)
 def test_cache_identity_strip_and_empty_capture(self):
  self.assertIn("_cw=st.wallet,_ct=(st.tasks||[]).slice(-50)",SRC)  # fix24 mac-format respelling
  self.assertEqual(SHELLGEN.count("if(!home0&&!scopeId0)await refreshState();"),2)
  self.assertIn("identity-key-decoupled+stale-render-gen+cache-identity-strip-v18",SRC)
  self.assertEqual(SHELLGEN.count("renderFresh(await"),9)  # fix24: composer slices consolidated render paths
  self.assertNotIn("render(await",SRC)
  self.assertIn("if(d&&d._genStale){callState(",SRC)
  self.assertIn("session:sid0,chat_id:chat0",SRC)
  self.assertIn("if(gen0!==_acctGen)return;",SRC)
 def test_legacy_guest_session_migrates(self):
  old=app._RECEIPT_KEY_ENV;old_cut=app._LEGACY_SIG_CUTOFF
  app._LEGACY_SIG_CUTOFF=9999999999  # fix24: cutoff 2026-12-30 passed; pin pre-sunset
  _old_home=app.HOME_FILE;app.HOME_FILE=tempfile.mktemp(suffix=".json")
  _old_anchor=os.environ.get("DEVON_SUNSET_ANCHOR_DIR");os.environ["DEVON_SUNSET_ANCHOR_DIR"]=tempfile.mkdtemp()
  try:
   app._RECEIPT_KEY_ENV="hunter2"
   g=app.personal_state();token=g["session"].rpartition(".")[0]
   home=app.load_home();home.setdefault("scopes",{})["guest:"+token]=app._blank();app.save_home(home)
   legacy=token+"."+hmac.new(b"hunter2",("guest-session:"+token).encode(),hashlib.sha256).hexdigest()[:32]
   scope,_=app.scope_of(legacy,"")
   self.assertEqual(scope,"guest:"+token)
   # unknown token with legacy sig: no existing home, refused
   scope2,_=app.scope_of("A"*24+"."+hmac.new(b"hunter2",b"guest-session:"+b"A"*24,hashlib.sha256).hexdigest()[:32],"")
   self.assertNotEqual(scope2,"guest:"+"A"*24)
  finally:
   app._RECEIPT_KEY_ENV=old;app._LEGACY_SIG_CUTOFF=old_cut;app.HOME_FILE=_old_home
   if _old_anchor is None:os.environ.pop("DEVON_SUNSET_ANCHOR_DIR",None)
   else:os.environ["DEVON_SUNSET_ANCHOR_DIR"]=_old_anchor
if __name__=="__main__":unittest.main()
