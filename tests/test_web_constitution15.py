import hashlib, os, shutil, subprocess, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
def helpers_js():
 a=app.HTML.index("let _compEndAt="); b=app.HTML.index("const normTitle=")
 lines=[l for l in app.HTML.splitlines() if l.startswith(("const acctRel=","const origHome="))]
 return app.HTML[a:b]+"\nlet account=null,sid=\"s1\",_homeId=\"h1\";\n"+"\n".join(lines)+"\n"
class Web15(unittest.TestCase):
 def test_helpers_executed_in_node(self):
  node=shutil.which("node")
  if not node: self.skipTest("node unavailable")
  js="let _ls={},_live=new Set();global.document={addEventListener:(t,h)=>{_ls[t]=(_ls[t]||[]).concat(h)},removeEventListener:(t,h)=>{if(_ls[t])_ls[t]=_ls[t].filter(x=>x!==h)},contains:t=>_live.has(t),body:{tagName:'BODY'},documentElement:{tagName:'HTML'}};\n"+helpers_js()+"""
const assert=require("assert");
const orig={id:"q",tagName:"TEXTAREA"},real={id:"q",tagName:"TEXTAREA"};
const clearer=_ls.keydown[_ls.keydown.length-1];
const arm=at=>{_compGen++;_compEndAt=at;_compEndTarget=orig;_compEndId="q";_compEndSig=_imeSig(orig)};
// non-text keys do NOT clear the compend guard
for(const k of ["Process","Unidentified","Dead","F5","Tab","Shift","ArrowDown","Home","CapsLock"]){
 arm(1000);clearer({key:k,target:real});
 assert.strictEqual(imeKey({key:"Enter",target:real},1010),true,k);}
arm(2000);clearer({key:"a",ctrlKey:true,target:real});
assert.strictEqual(imeKey({key:"Enter",target:real},2010),true,"ctrl-a");
arm(3000);clearer({key:"a",metaKey:true,target:real});
assert.strictEqual(imeKey({key:"Enter",target:real},3010),true,"meta-a");
// text / edit keys clear
for(const k of ["a"," ","Backspace","Delete","é","😀"]){
 arm(4000);clearer({key:k,target:real});
 assert.strictEqual(imeKey({key:"Enter",target:real},4010),false,k);}
// arrows on button/summary mark away; textarea does not (web16: select/range do)
const btn={tagName:"BUTTON",dataset:{},getBoundingClientRect:()=>({left:0,right:10,top:0,bottom:10,width:10,height:10})};
let aw=awayWatch(btn);let kh=_ls.keydown[_ls.keydown.length-1];
kh({key:"ArrowDown",target:{tagName:"TEXTAREA"}});assert.strictEqual(aw.away,false);
kh({key:"ArrowUp",target:{tagName:"SELECT"}});assert.strictEqual(aw.away,true);aw.stop();aw=awayWatch(btn);kh=_ls.keydown[_ls.keydown.length-1];
kh({key:"ArrowLeft",target:{tagName:"INPUT",type:"range"}});assert.strictEqual(aw.away,true);aw.stop();aw=awayWatch(btn);kh=_ls.keydown[_ls.keydown.length-1];
kh({key:"ArrowDown",target:{tagName:"SUMMARY"}});assert.strictEqual(aw.away,true);aw.stop();
aw=awayWatch(btn);kh=_ls.keydown[_ls.keydown.length-1];
kh({key:"ArrowRight",target:btn});assert.strictEqual(aw.away,true);aw.stop();
// acctRel: empty home0 same-name new sid = changed (no false same)
account="anu";sid="s2";_homeId="h2";
assert.strictEqual(acctRel("anu","s1",""),"changed");
assert.strictEqual(acctRel("anu","s2",""),"same");
account=null;sid="s9";assert.strictEqual(acctRel(null,"s1",""),"changed");
assert.strictEqual(acctRel(null,"s9",""),"same");
_homeId="h1";account="anu";sid="s2";
assert.strictEqual(acctRel("anu","s1","h1"),"same");
console.log("helpers-ok");"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr); self.assertIn("helpers-ok",r.stdout)
 def test_home_id_hmac(self):
  g=app.personal_state(); hid=g["home_id"]
  self.assertEqual(len(hid),32)
  self.assertTrue(all(c in "0123456789abcdef" for c in hid))
  # not the unsalted scope hash for any guessable scope shape
  for scope in ("owner","guest","user:web15user","web15user"):
   self.assertNotEqual(hid,hashlib.sha256(scope.encode()).hexdigest()[:32])
   self.assertNotEqual(hid,hashlib.sha256(scope.encode()).hexdigest()[:16])
  g2=app.personal_state(session=g["session"]); self.assertEqual(hid,g2["home_id"])
  u=app.auth_action("register",username="web15user",password="<redacted>")
  self.assertNotEqual(u["state"]["home_id"],hid)
  self.assertNotEqual(u["state"]["home_id"],
   hashlib.sha256(b"user:web15user").hexdigest()[:32])
 def test_artgo_refocus_btn(self):
  self.assertIn("refocus(true);return false",app.HTML)
  self.assertIn("preferBtn&&document.contains(b)&&!b.disabled",app.HTML)
 def test_health_v15(self):
  src=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")).read()
  self.assertIn("ime-clearer-text+away-arrows+acctrel-no-samename+home-hmac+artgo-refocus-btn-v15",src)
if __name__=="__main__": unittest.main()
