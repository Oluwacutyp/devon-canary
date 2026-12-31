import os, shutil, subprocess, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
def helpers_js():
 a=app.HTML.index("let _compEndAt="); b=app.HTML.index('document.addEventListener("compositionend"')
 nt=[l for l in app.HTML.splitlines() if l.startswith("const normTitle=")][0]
 return app.HTML[a:b]+"\n"+nt+"\n"
class Web13(unittest.TestCase):
 def test_helpers_executed_in_node(self):
  node=shutil.which("node")
  if not node: self.skipTest("node unavailable")
  js="let _ls={},_live=new Set();global.document={addEventListener:(t,h)=>{_ls[t]=h},removeEventListener:(t,h)=>{if(_ls[t]===h)delete _ls[t]},contains:t=>_live.has(t),body:{},documentElement:{}};\n"+helpers_js()+"""
const assert=require("assert");
// wrong-field detached consume does not kill guard for the real recreated field
const orig={id:"q",tagName:"TEXTAREA"},wrong={id:"q",tagName:"TEXTAREA"},real={id:"q",tagName:"TEXTAREA"};
_compEndAt=1000;_compEndTarget=orig;_compEndId="q";_compEndSig=_imeSig(orig);
assert.strictEqual(imeKey({key:"Enter",target:wrong},1010),true);
assert.strictEqual(imeKey({key:"Enter",target:wrong},1020),false);
assert.strictEqual(imeKey({key:"Enter",target:real},1030),true);
assert.strictEqual(imeKey({key:"Enter",target:orig},1040),true);
assert.strictEqual(imeKey({key:"Enter",target:orig},1045),false);
// 229 on another field does not consume this guard
_compEndAt=2000;_compEndTarget=orig;_compEndId="q";_compEndSig=_imeSig(orig);_live.add(orig);
assert.strictEqual(imeKey({key:"Enter",keyCode:229,target:wrong},2010),true);
assert.strictEqual(imeKey({key:"Enter",target:orig},2020),true);_live.delete(orig);
// away: wheel scroll marks away, empty click does not clobber lastOther, height-0 rect not back
const btn={tagName:"BUTTON",getBoundingClientRect:()=>({left:10,right:110,top:10,bottom:10,width:100,height:0})};
const other={tagName:"BUTTON",dataset:{artpin:"a1"}};const aw=awayWatch(btn);
_ls.pointerdown({target:other,clientX:500,clientY:500});assert.strictEqual(aw.away,true);assert.strictEqual(aw.lastOther,other);
_ls.pointerdown({target:{tagName:"DIV"},clientX:500,clientY:500});assert.strictEqual(aw.lastOther,other);
_ls.focusin({target:btn});assert.strictEqual(aw.away,false);
_ls.wheel({});assert.strictEqual(aw.away,true);assert.strictEqual(aw.lastOther,null);
_ls.pointerdown({target:{contains:t=>t===btn},clientX:50,clientY:10});assert.strictEqual(aw.away,true);
aw.stop();assert.strictEqual(_ls.wheel,undefined);assert.strictEqual(_ls.pointerdown,undefined);
// rename normTitle: Python-only whitespace collapses like server
assert.strictEqual(normTitle("a\\u0085b\\u001cc"),"a b c");
assert.strictEqual(normTitle("\\u0085 a  b \\u001f"),"a b");
assert.strictEqual(normTitle("\\ufeffkept"),"\\ufeffkept");
// second composition cycle: spent from cycle 1 must not unguard recreated field
_compGen++;_compEndAt=3000;_compEndTarget=orig;_compEndId="q";_compEndSig=_imeSig(orig);
assert.strictEqual(imeKey({key:"Enter",target:real},3010),true);
console.log("helpers-ok");"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr); self.assertIn("helpers-ok",r.stdout)
 def test_save_identity_kind_relation(self):
  self.assertIn("a.title===sentTitle&&a.content===sentContent",app.HTML)
  self.assertNotIn("a.title===text.slice(0,60)",app.HTML+app.SW_JS)
  self.assertIn("saved under another kind",app.HTML)
  self.assertIn("acctRel(name0,sid0,home0,scope0,scopeId0)",app.HTML)
  self.assertNotIn('"migrated"',app.HTML+app.SW_JS)
  self.assertIn("saved under another title",app.HTML)
  self.assertIn("origHome(name0)",app.HTML)
 def test_away_fallback_and_hero_identity(self):
  self.assertIn('lo.id==="artsearch"',app.HTML)
  self.assertIn('lo.tagName==="SUMMARY"',app.HTML)
  self.assertIn("if(aw.away)refocus()",app.HTML)
  self.assertIn("hj===hj0",app.HTML)
  self.assertIn("window._heroSeq",app.HTML)
 def test_health_v13(self):
  src=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")).read()
  self.assertIn("ime-spent+away-wheel+save-identity+rename-ws+hero-el-v13",src)
if __name__=="__main__": unittest.main()
