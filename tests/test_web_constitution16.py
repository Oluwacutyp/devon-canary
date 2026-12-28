import hashlib, hmac, os, shutil, subprocess, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
def helpers_js():
 a=app.HTML.index("let _compEndAt="); b=app.HTML.index("const normTitle=")
 lines=[l for l in app.HTML.splitlines() if l.startswith(("const acctRel=","const origHome="))]
 return app.HTML[a:b]+"\nlet account=null,sid=\"s1\",_homeId=\"h1\",_scope=\"guest\";\n"+"\n".join(lines)+"\n"
class Web16(unittest.TestCase):
 def test_helpers_executed_in_node(self):
  node=shutil.which("node")
  if not node: self.skipTest("node unavailable")
  js="let _ls={},_live=new Set();global.document={addEventListener:(t,h)=>{_ls[t]=(_ls[t]||[]).concat(h)},removeEventListener:(t,h)=>{if(_ls[t])_ls[t]=_ls[t].filter(x=>x!==h)},contains:t=>_live.has(t),body:{tagName:'BODY'},documentElement:{tagName:'HTML'}};\n"+helpers_js()+"""
const assert=require("assert");
const btn={tagName:"BUTTON",dataset:{},getBoundingClientRect:()=>({left:0,right:10,top:0,bottom:10,width:10,height:10})};
const other={tagName:"BUTTON",dataset:{}};
const fresh=()=>{const aw=awayWatch(btn);return[aw,_ls.keydown[_ls.keydown.length-1]]};
// Space/Enter on the watched button itself is NOT away
let[aw,kh]=fresh();
kh({key:" ",target:btn});assert.strictEqual(aw.away,false);
kh({key:"Enter",target:btn});assert.strictEqual(aw.away,false);aw.stop();
// Space/Enter on another button/summary/link marks away + lastOther
for(const t of[other,{tagName:"SUMMARY"},{tagName:"A",href:"#/chat"}]){
 for(const k of[" ","Enter"]){[aw,kh]=fresh();kh({key:k,target:t});
  assert.strictEqual(aw.away,true,k+" "+t.tagName);
  assert.strictEqual(aw.lastOther,t);aw.stop();}}
// range/radio/select arrows + checkbox space mark away
for(const t of[{tagName:"INPUT",type:"range"},{tagName:"INPUT",type:"radio"},
 {tagName:"SELECT"}]){[aw,kh]=fresh();
 kh({key:"ArrowDown",target:t});assert.strictEqual(aw.away,true,t.type||t.tagName);
 assert.strictEqual(aw.lastOther,t);aw.stop();}
[aw,kh]=fresh();kh({key:" ",target:{tagName:"INPUT",type:"checkbox"}});
assert.strictEqual(aw.away,true);aw.stop();
// text editing keys stay not-away: arrows, Space, Enter in editing fields
[aw,kh]=fresh();
kh({key:"ArrowDown",target:{tagName:"TEXTAREA"}});assert.strictEqual(aw.away,false);
kh({key:"ArrowLeft",target:{tagName:"INPUT",type:"text"}});assert.strictEqual(aw.away,false);
kh({key:" ",target:{tagName:"TEXTAREA"}});assert.strictEqual(aw.away,false);
kh({key:"Enter",target:{tagName:"TEXTAREA"}});assert.strictEqual(aw.away,false);
kh({key:" ",target:{tagName:"INPUT",type:"password"}});assert.strictEqual(aw.away,false);
kh({key:"Enter",target:{tagName:"INPUT",type:"search"}});assert.strictEqual(aw.away,false);
kh({key:" ",target:{tagName:"DIV",isContentEditable:true,tabIndex:0}});assert.strictEqual(aw.away,false);
// modifier / composing activation keys are not activation
kh({key:" ",ctrlKey:true,target:other});assert.strictEqual(aw.away,false);
kh({key:"Enter",metaKey:true,target:other});assert.strictEqual(aw.away,false);
kh({key:"Enter",isComposing:true,target:other});assert.strictEqual(aw.away,false);
aw.stop();
// number/date arrows mark away; disabled select arrow does not
[aw,kh]=fresh();kh({key:"ArrowUp",target:{tagName:"INPUT",type:"number"}});
assert.strictEqual(aw.away,true);aw.stop();
[aw,kh]=fresh();kh({key:"ArrowDown",target:{tagName:"SELECT",disabled:true}});
assert.strictEqual(aw.away,false);aw.stop();
// acctRel scope: owner<->guest toggle reads changed even with empty home0
account=null;sid="s1";_homeId="";_scope="owner";
assert.strictEqual(acctRel(null,"s1","","guest"),"changed");
assert.strictEqual(acctRel(null,"s1","","owner"),"same");
_scope="guest";
assert.strictEqual(acctRel(null,"s1","","owner"),"changed");
assert.strictEqual(acctRel(null,"s1","","guest"),"same");
// scope known at start, unknown now = changed (unproven)
_scope="";assert.strictEqual(acctRel(null,"s1","","guest"),"changed");
// no scope0 captured: legacy exact account+sid path unchanged
_scope="owner";assert.strictEqual(acctRel(null,"s1",""),"same");
assert.strictEqual(acctRel(null,"s2",""),"changed");
// home-known path still wins when scope matches
_homeId="h1";_scope="user";account="anu";sid="s9";
assert.strictEqual(acctRel("anu","s1","h1","user"),"same");
assert.strictEqual(acctRel("anu","s1","h1","guest"),"changed");
console.log("helpers-ok");"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr); self.assertIn("helpers-ok",r.stdout)
 def test_home_id_stable_key(self):
  src=open(os.path.join(os.path.dirname(os.path.dirname(
   os.path.abspath(__file__))),"app.py")).read()
  self.assertIn("def _home_key():",src)
  self.assertIn('hmac.new(_home_key(),("home-id:"+scope)',src)
  self.assertNotIn("or OWNER_KEY",src)
  old_cache=app._HOME_KEY_CACHE
  try:
   app._HOME_KEY_CACHE=None
   k1=app._home_key()
   self.assertEqual(len(k1),64)
   # persisted in HOME_FILE, reload-stable (reboot without receipt key)
   home=app.load_home(); self.assertEqual(home.get("home_key"),k1.decode())
   app._HOME_KEY_CACHE=None
   self.assertEqual(app._home_key(),k1)
   g=app.personal_state(); hid=g["home_id"]
   g2=app.personal_state(session=g["session"])
   self.assertEqual(hid,g2["home_id"]); self.assertEqual(len(hid),32)
   # not an owner-key dictionary oracle: sig/home_id are not keyed
   # by any human-chosen owner key material
   token=g["session"].rpartition(".")[0]
   for guess in (b"demo",b"password",b"owner"):
    self.assertNotEqual(g["session"].rpartition(".")[2],
     hmac.new(guess,("guest-session:"+token).encode(),
      hashlib.sha256).hexdigest()[:32])
    self.assertNotEqual(hid,hmac.new(guess,
     ("home-id:guest:"+token).encode(),hashlib.sha256).hexdigest()[:32])
   for scope in ("owner","guest","user:web16user"):
    self.assertNotEqual(hid,hashlib.sha256(scope.encode()).hexdigest()[:32])
  finally:
   app._HOME_KEY_CACHE=old_cache
 def test_refocus_btn_first(self):
  i=app.HTML.index("if(preferBtn&&document.contains(b)&&!b.disabled)b.focus()")
  j=app.HTML.index("else if(n&&!n.disabled)n.focus()")
  self.assertLess(i,j)
 def test_health_v16_scope_wiring(self):
  src=open(os.path.join(os.path.dirname(os.path.dirname(
   os.path.abspath(__file__))),"app.py")).read()
  self.assertIn("away-act-ctl+acctrel-scope+home-stablekey+refocus-btn-first-v16",src)
  self.assertEqual(src.count("_scope=st.scope"),2)
  self.assertEqual(src.count("scope0=_scope"),4)  # web19 recapture x2
  self.assertEqual(src.count("acctRel(name0,sid0,home0,scope0,scopeId0)"),4)
if __name__=="__main__": unittest.main()
