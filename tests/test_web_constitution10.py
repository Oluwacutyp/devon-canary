import os, shutil, subprocess, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
def helpers_js():
 lines=[l for l in app.HTML.splitlines() if l.startswith(("let _compEndAt=","const imeKey=","const ambigErr=","const awayWatch="))]
 assert len(lines)==4, lines
 return "\n".join(lines)
class Web10(unittest.TestCase):
 def test_helpers_executed_in_node(self):
  node=shutil.which("node")
  if not node: self.skipTest("node unavailable")
  js="let _ls={};global.document={addEventListener:(t,h)=>{_ls[t]=h},removeEventListener:(t,h)=>{if(_ls[t]===h)delete _ls[t]}};\n"+helpers_js()+"""
const assert=require("assert");
const tgt={id:"q"},other={id:"x"};
assert.strictEqual(imeKey({key:"Enter",keyCode:13,target:tgt},1000),false);
_compEndAt=1000;_compEndTarget=tgt;
assert.strictEqual(imeKey({key:"Enter",keyCode:13,target:tgt},1030),true);
assert.strictEqual(imeKey({key:"Escape",target:tgt},1050),true);
assert.strictEqual(imeKey({key:"Enter",keyCode:13,target:tgt},1051),false);
assert.strictEqual(imeKey({key:"Enter",keyCode:13,target:other},1030),false);
assert.strictEqual(imeKey({key:"a",target:tgt},1030),false);
assert.strictEqual(imeKey({isComposing:true},9999),true);
assert.strictEqual(ambigErr(new Error("That took too long — x")),true);
assert.strictEqual(ambigErr(new TypeError("Failed to fetch")),true);
assert.strictEqual(ambigErr(Object.assign(new Error("x"),{name:"AbortError"})),true);
assert.strictEqual(ambigErr(new Error("artifact not found")),false);
assert.strictEqual(ambigErr(new Error("Account action running")),false);
assert.strictEqual(ambigErr(null),false);
assert.strictEqual(ambigErr(new SyntaxError("Unexpected token <")),true);
const btn={};const aw=awayWatch(btn);
_ls.pointerdown({target:btn});assert.strictEqual(aw.away,false);
_ls.pointerdown({target:other});assert.strictEqual(aw.away,true);
_ls.focusin({target:btn});aw.stop();assert.strictEqual(_ls.pointerdown,undefined);assert.strictEqual(_ls.focusin,undefined);
console.log("helpers-ok");"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr); self.assertIn("helpers-ok",r.stdout)
 def test_compend_listener(self):
  self.assertIn('document.addEventListener("compositionend"',app.HTML)
 def test_artgo_ambig_reconcile(self):
  self.assertIn("if(ambigErr(e)){toast(\"That may have landed",app.HTML)
  self.assertIn("Save may have landed",app.HTML)
 def test_focus_away(self):
  self.assertIn("const aw=awayWatch(b)",app.HTML)
  self.assertIn("const aw=awayWatch(sv)",app.HTML)
  self.assertIn("if(aw.away)return",app.HTML)
 def test_hero_touched_and_refused(self):
  self.assertIn('e.target.dataset.touched="1"',app.HTML)
  self.assertIn("!refused&&(!hv||(!hj.dataset.touched",app.HTML)
  self.assertIn("sendQueue.length>=3",app.HTML)
  self.assertIn("!hv||(!hj.dataset.touched",app.HTML)
 def test_health_v10(self):
  src=open(os.path.join(os.path.dirname(os.path.dirname(
      os.path.abspath(__file__))),"app.py")).read()
  self.assertIn("safari-compend+ambig-reconcile+focus-away-v10",src)
if __name__=="__main__": unittest.main()
