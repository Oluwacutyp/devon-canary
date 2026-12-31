import hashlib,hmac,os,sys,tempfile,time,unittest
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
class Web19(unittest.TestCase):
 def _legacy(self,token,key="hunter2"):
  return token+"."+hmac.new(key.encode(),("guest-session:"+token).encode(),hashlib.sha256).hexdigest()[:32]
 def test_legacy_sig_sunset_after_grace(self):
  old=app._RECEIPT_KEY_ENV;old_cut=app._LEGACY_SIG_CUTOFF
  app._LEGACY_SIG_CUTOFF=9999999999  # fix24: cutoff passed; pin pre-sunset
  _old_home=app.HOME_FILE;app.HOME_FILE=tempfile.mktemp(suffix=".json")
  _old_anchor=os.environ.get("DEVON_SUNSET_ANCHOR_DIR");os.environ["DEVON_SUNSET_ANCHOR_DIR"]=tempfile.mkdtemp()
  try:
   app._RECEIPT_KEY_ENV="hunter2"
   g=app.personal_state();token=g["session"].rpartition(".")[0]
   home=app.load_home();home.setdefault("scopes",{})["guest:"+token]=app._blank();app.save_home(home)
   scope,_=app.scope_of(self._legacy(token),"");self.assertEqual(scope,"guest:"+token)
   # first migration recorded by token hash only, raw token absent
   home=app.load_home();mig=home.get("legacy_sig_migrated") or {}
   th=hashlib.sha256(token.encode()).hexdigest();self.assertIn(th,mig);self.assertNotIn(token,str(mig))
   # inside grace: still accepted (concurrent pre-update requests)
   scope,_=app.scope_of(self._legacy(token),"");self.assertEqual(scope,"guest:"+token)
   # past grace: refused forever, fresh guest instead
   mig[th]=time.time()-app._LEGACY_SIG_GRACE-10;home["legacy_sig_migrated"]=mig;app.save_home(home)
   scope,_=app.scope_of(self._legacy(token),"");self.assertNotEqual(scope,"guest:"+token)
   # new-sig session unaffected by sunset
   scope,_=app.scope_of(g["session"],"");self.assertEqual(scope,"guest:"+token)
  finally:
   app._RECEIPT_KEY_ENV=old;app._LEGACY_SIG_CUTOFF=old_cut;app.HOME_FILE=_old_home
   if _old_anchor is None:os.environ.pop("DEVON_SUNSET_ANCHOR_DIR",None)
   else:os.environ["DEVON_SUNSET_ANCHOR_DIR"]=_old_anchor
 def test_home_key_flock_mint(self):
  self.assertIn('os.open(HOME_FILE + ".keylock"',SRC)
  self.assertIn("fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)",SRC)
  k=app._home_key();self.assertEqual(len(k),64)
  self.assertTrue(app._identity_key_persisted())
 def test_cache_allowlist_quota_partial_merge(self):
  self.assertIn("_cw=st.wallet,_ct=(st.tasks||[]).slice(-50)",SRC)  # web22 mac format
  self.assertNotIn("delete _c.scope_id",SRC)
  self.assertIn('catch(e){cacheClearOwn(_cs)}',SRC)
  self.assertIn("st.scope_id===lastState.scope_id",SRC);self.assertIn('const _ownCounts=!!(st.counts&&"artifacts"in st.counts)',SRC)
 def test_switch_clear_queue_draft_outbox(self):
  self.assertIn("function acctSwitchClear(keepOutbox,keepLocal,draft0){lastState=null;",SRC)
  self.assertIn('localStorage.removeItem("devon-draft")',SRC)
  self.assertIn('acctSwitchClear(action==="register"||(prevAcct&&prevAcct===d.username)',SRC)
  self.assertIn("acctSwitchClear(prevAcct&&prevAcct===d.username",SRC)  # recognize
  self.assertIn('swSwitch(w,sid,_ob)',SRC)  # web21 atomic switch + old-SW clear
 def test_empty_capture_baseline_before_dispatch(self):
  self.assertEqual(SHELLGEN.count("const _g0=_acctGen,_s0=sid;const _ok=await refreshState();if(!_ok||_g0!==_acctGen||_s0!==sid)"),2)
  self.assertIn("legacy-sunset+cache-allowlist+switch-clear+empty-capture-baseline-v19",SRC)
 def test_breaker19_incorporated(self):
  self.assertIn("_LEGACY_SIG_CUTOFF = 1798588800",SRC)
  self.assertIn('window.addEventListener("storage"',SRC)
  self.assertIn("if(gen0!==_acctGen)return;",SRC)  # flushOutboxPage guard
  old=app._RECEIPT_KEY_ENV
  try:
   app._RECEIPT_KEY_ENV="hunter2"
   g=app.personal_state();token=g["session"].rpartition(".")[0]
   home=app.load_home();home.setdefault("scopes",{})["guest:"+token]=app._blank()
   th=hashlib.sha256(token.encode()).hexdigest()
   home["legacy_sig_migrated"]={th:float("inf")};app.save_home(home)
   scope,_=app.scope_of(self._legacy(token),"");self.assertNotEqual(scope,"guest:"+token)
   # stale peer save cannot erase home_key/tombstone
   stale={"scopes":{}};app.save_home(stale);disk=app.load_home()
   self.assertTrue(disk.get("home_key"));self.assertIn(th,disk.get("legacy_sig_migrated") or {})
  finally:app._RECEIPT_KEY_ENV=old
if __name__=="__main__":unittest.main()
