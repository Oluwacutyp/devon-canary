import os, shutil, subprocess, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
def helpers_js():
 a=app.HTML.index("let _compEndAt="); b=app.HTML.index("const normTitle=")
 lines=[l for l in app.HTML.splitlines() if l.startswith(("const acctRel=","const origHome="))]
 return app.HTML[a:b]+"\nlet account=null,sid=\"s1\",_homeId=\"h1\";\n"+"\n".join(lines)+"\n"
class Web14(unittest.TestCase):
 def test_helpers_executed_in_node(self):
  node=shutil.which("node")
  if not node: self.skipTest("node unavailable")
  js="let _ls={},_live=new Set();global.document={addEventListener:(t,h)=>{_ls[t]=(_ls[t]||[]).concat(h)},removeEventListener:(t,h)=>{if(_ls[t])_ls[t]=_ls[t].filter(x=>x!==h)},contains:t=>_live.has(t),body:{tagName:'BODY'},documentElement:{tagName:'HTML'}};\n"+helpers_js()+"""
const assert=require("assert");
const orig={id:"q",tagName:"TEXTAREA"},real={id:"q",tagName:"TEXTAREA"},other={id:"z",tagName:"TEXTAREA"};
// 229 on recreated field spends guard for that field: next plain Enter passes
_compGen++;_compEndAt=1000;_compEndTarget=orig;_compEndId="q";_compEndSig=_imeSig(orig);
assert.strictEqual(imeKey({key:"Enter",keyCode:229,target:real},1010),true);
assert.strictEqual(imeKey({key:"Enter",target:real},1020),false);
// guard still protects a different recreated instance / orig
const real2={id:"q",tagName:"TEXTAREA"};
assert.strictEqual(imeKey({key:"Enter",target:real2},1030),true);
assert.strictEqual(imeKey({key:"Enter",target:orig},1040),true);
// 229 on unrelated field does not spend
_compGen++;_compEndAt=2000;_compEndTarget=orig;_compEndId="q";_compEndSig=_imeSig(orig);
assert.strictEqual(imeKey({key:"Enter",keyCode:229,target:other},2010),true);
assert.strictEqual(imeKey({key:"Enter",target:real},2020),true);
// typing clearer on recreated field clears stale guard; modifier does not
_compGen++;_compEndAt=3000;_compEndTarget=orig;_compEndId="q";_compEndSig=_imeSig(orig);
const clearer=_ls.keydown[_ls.keydown.length-1];
clearer({key:"Shift",target:real});assert.strictEqual(imeKey({key:"Enter",target:real2},3010),true);
_compGen++;_compEndAt=4000;_compEndTarget=orig;_compEndId="q";_compEndSig=_imeSig(orig);
clearer({key:"a",target:real});assert.strictEqual(imeKey({key:"Enter",target:real},4010),false);
// PageDown on focused button marks away; in textarea does not; space on button does not
const btn={tagName:"BUTTON",dataset:{},getBoundingClientRect:()=>({left:0,right:10,top:0,bottom:10,width:10,height:10})};
const aw=awayWatch(btn);const kh=_ls.keydown[_ls.keydown.length-1];
kh({key:" ",target:btn});assert.strictEqual(aw.away,false);
kh({key:"PageDown",target:{tagName:"TEXTAREA"}});assert.strictEqual(aw.away,false);
kh({key:"PageDown",target:btn});assert.strictEqual(aw.away,true);
// foc tightening: disabled button / hidden input / href-less anchor not lastOther
const pd=_ls.pointerdown[_ls.pointerdown.length-1];
pd({target:{tagName:"BUTTON",disabled:true,closest:()=>({tagName:"BUTTON",disabled:true})},clientX:500,clientY:500});
assert.strictEqual(aw.lastOther,null);
pd({target:{tagName:"INPUT",type:"hidden",closest:()=>({tagName:"INPUT",type:"hidden"})},clientX:500,clientY:500});
assert.strictEqual(aw.lastOther,null);
pd({target:{tagName:"A",closest:()=>({tagName:"A",getAttribute:()=>null})},clientX:500,clientY:500});
assert.strictEqual(aw.lastOther,null);
const det={tagName:"DETAILS",dataset:{artid:"a9"},closest:()=>null};
pd({target:det,clientX:500,clientY:500});assert.strictEqual(aw.lastOther,det);
const good={tagName:"BUTTON",dataset:{artpin:"a1"}};
pd({target:good,clientX:500,clientY:500});assert.strictEqual(aw.lastOther,good);
aw.stop();
// acctRel home identity: same name new home = changed; owner toggle = changed; same home new sid = same
account="anu";sid="s2";_homeId="h2";
assert.strictEqual(acctRel("anu","s1","h1"),"changed");
_homeId="h1";assert.strictEqual(acctRel("anu","s1","h1"),"same");
account=null;_homeId="hOwner";assert.strictEqual(acctRel(null,"s1","hGuest"),"changed");
_homeId="";assert.strictEqual(acctRel("anu","s1","h1"),"changed");
assert.strictEqual(origHome(null),"your original guest home");
assert.strictEqual(origHome("anu"),"the original account");
console.log("helpers-ok");"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr); self.assertIn("helpers-ok",r.stdout)
 def test_home_id_server(self):
  g=app.personal_state(); self.assertTrue(g["home_id"])
  g2=app.personal_state(session=g["session"]); self.assertEqual(g["home_id"],g2["home_id"])
  u=app.auth_action("register",username="web14user",password="correct horse battery")
  self.assertNotEqual(u["state"]["home_id"],g["home_id"])
  self.assertEqual(u["state"]["account"],"web14user")
 def test_wording_and_delegation(self):
  self.assertIn("save here too",app.HTML)
  self.assertIn('e.target.id==="herojob"',app.HTML)
  self.assertNotIn('getElementById("herojob").addEventListener',app.HTML+app.SW_JS)
  self.assertIn("b.disabled=false;toast(!name0&&account?",app.HTML)
 def test_health_v14(self):
  src=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")).read()
  self.assertIn("ime229-recreated+away-pagedown+home-id+guest-home+hero-deleg-v14",src)
if __name__=="__main__": unittest.main()
