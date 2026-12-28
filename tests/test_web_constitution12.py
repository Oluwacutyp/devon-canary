import os, shutil, subprocess, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
def helpers_js():
 a=app.HTML.index("let _compEndAt="); b=app.HTML.index('document.addEventListener("compositionend"')
 return app.HTML[a:b]
class Web12(unittest.TestCase):
 def test_helpers_executed_in_node(self):
  node=shutil.which("node")
  if not node: self.skipTest("node unavailable")
  js="let _ls={},_live=new Set();global.document={addEventListener:(t,h)=>{_ls[t]=h},removeEventListener:(t,h)=>{if(_ls[t]===h)delete _ls[t]},contains:t=>_live.has(t)};\n"+helpers_js()+"""
const assert=require("assert");
const tgt={id:"q",tagName:"TEXTAREA"},collide={id:"q",tagName:"INPUT"},recreated={id:"q",tagName:"TEXTAREA"};
// id collision: original still live in document -> other element not guarded
_live.add(tgt);_compEndAt=1000;_compEndTarget=tgt;_compEndId="q";_compEndSig=_imeSig(tgt);
assert.strictEqual(imeKey({key:"Enter",target:collide},1010),false);
// detached original + recreated same id -> guarded one-shot
_live.delete(tgt);
assert.strictEqual(imeKey({key:"Enter",target:recreated},1020),true);
assert.strictEqual(imeKey({key:"Enter",target:recreated},1030),false);
// no-id recreated matched by signature only when detached
const noid={tagName:"INPUT",type:"text",name:"note",placeholder:"Add"},noid2={tagName:"INPUT",type:"text",name:"note",placeholder:"Add"},noidBad={tagName:"INPUT",type:"text",name:"other",placeholder:"Add"};
_compEndAt=2000;_compEndTarget=noid;_compEndId="";_compEndSig=_imeSig(noid);
assert.strictEqual(imeKey({key:"Enter",target:noidBad},2010),false);
assert.strictEqual(imeKey({key:"Enter",target:noid2},2020),true);
// away: return-click coordinates on disabled button clear away; lastOther tracked
const btn={getBoundingClientRect:()=>({left:10,right:110,top:10,bottom:50,width:100,height:40})};
const other={dataset:{artpin:"a1"}};const aw=awayWatch(btn);
_ls.pointerdown({target:other,clientX:500,clientY:500});assert.strictEqual(aw.away,true);assert.strictEqual(aw.lastOther,other);
_ls.pointerdown({target:{contains:t=>false},clientX:50,clientY:30});assert.strictEqual(aw.away,true);
_ls.pointerdown({target:{contains:t=>t===btn},clientX:50,clientY:30});assert.strictEqual(aw.away,false);assert.strictEqual(aw.lastOther,null);
_ls.pointerdown({target:other,clientX:500,clientY:500});assert.strictEqual(aw.away,true);
aw.stop();
// sig must not override id mismatch; bare sig never matches; 229 consumes guard
const city1={id:"set-city",tagName:"INPUT",type:"text",placeholder:"Your city"},city2={id:"ob-city",tagName:"INPUT",type:"text",placeholder:"Your city"};
_compEndAt=3000;_compEndTarget=city1;_compEndId="set-city";_compEndSig=_imeSig(city1);
assert.strictEqual(imeKey({key:"Enter",target:city2},3010),false);
const bare={tagName:"INPUT",type:"text"},bare2={tagName:"INPUT",type:"text"};
_compEndAt=4000;_compEndTarget=bare;_compEndId="";_compEndSig=_imeSig(bare);
assert.strictEqual(imeKey({key:"Enter",target:bare2},4010),false);
_compEndAt=5000;_compEndTarget=tgt;_compEndId="q";_compEndSig=_imeSig(tgt);
assert.strictEqual(imeKey({key:"Enter",keyCode:229,target:tgt},5010),true);
assert.strictEqual(imeKey({key:"Enter",target:tgt},5020),false);
console.log("helpers-ok");"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr); self.assertIn("helpers-ok",r.stdout)
 def test_acct_reconcile_and_title_kind(self):
  self.assertIn('a.kind==="reply"',app.HTML)
  self.assertIn("Account changed while saving",app.HTML)
  self.assertIn("Account changed — check the artifact in the original account",app.HTML)
  self.assertIn("may be beyond it (full or pinned list)",app.HTML)
  self.assertIn("_acctGen++",app.HTML);self.assertIn("gen0!==_acctGen",app.HTML)
  self.assertIn('title:[...text].slice(0,60).join("")',app.HTML)
 def test_hero_seq(self):
  self.assertIn("touchedSeq",app.HTML)
  self.assertIn('===seq0)delete hj.dataset.touched',app.HTML)
 def test_health_v12(self):
  src=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")).read()
  self.assertIn("ime-sig+away-rect+acct-reconcile+hero-seq-v12",src)
if __name__=="__main__": unittest.main()
