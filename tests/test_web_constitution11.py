import os, shutil, subprocess, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
def helpers_js():
 a=app.HTML.index("let _compEndAt="); b=app.HTML.index('document.addEventListener("compositionend"')
 return app.HTML[a:b]
class Web11(unittest.TestCase):
 def test_helpers_executed_in_node(self):
  node=shutil.which("node")
  if not node: self.skipTest("node unavailable")
  js="let _ls={};global.document={addEventListener:(t,h)=>{_ls[t]=h},removeEventListener:(t,h)=>{if(_ls[t]===h)delete _ls[t]}};\n"+helpers_js()+"""
const assert=require("assert");
const tgt={id:"q"},recreated={id:"q"},other={id:"x"};
// one-shot: first Enter after compend guarded, legit second Enter passes
_compEndAt=1000;_compEndTarget=tgt;_compEndId="q";
assert.strictEqual(imeKey({key:"Enter",target:tgt},1030),true);
assert.strictEqual(imeKey({key:"Enter",target:tgt},1040),false);
// same event object memoized (globalsearch+hitKeys double call)
_compEndAt=2000;_compEndTarget=tgt;_compEndId="q";
const ev={key:"Enter",target:tgt};
assert.strictEqual(imeKey(ev,2010),true);
assert.strictEqual(imeKey(ev,2010),true);
// recreated target matched by id
_compEndAt=3000;_compEndTarget=tgt;_compEndId="q";
assert.strictEqual(imeKey({key:"Enter",target:recreated},3020),true);
// event timeStamp used when no now (long-task handler delay)
_compEndAt=4000;_compEndTarget=tgt;_compEndId="q";
assert.strictEqual(imeKey({key:"Enter",target:tgt,timeStamp:4030}),true);
_compEndAt=5000;_compEndTarget=tgt;_compEndId="q";
assert.strictEqual(imeKey({key:"Enter",target:tgt,timeStamp:5100}),false);
// away then return clears
const btn={};const aw=awayWatch(btn);
_ls.pointerdown({target:other});assert.strictEqual(aw.away,true);
_ls.focusin({target:btn});assert.strictEqual(aw.away,false);
_ls.focusin({target:other});assert.strictEqual(aw.away,true);
aw.stop();assert.strictEqual(_ls.pointerdown,undefined);
console.log("helpers-ok");"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr); self.assertIn("helpers-ok",r.stdout)
 def test_reconcile_verify(self):
  self.assertIn("It landed ✓ — no need to retry.",app.HTML)
  self.assertIn("It did not land — safe to retry.",app.HTML)
  self.assertIn("check the artifact before retrying",app.HTML)
  self.assertIn("saving again will not duplicate it",app.HTML)
 def test_hero_accept_only(self):
  self.assertIn("const r=await send(v)",app.HTML)
  self.assertIn("if(r&&hj===hj0&&hj.value.trim()===v&&(window._heroSeq||0)===seq0)delete hj.dataset.touched",app.HTML)
 def test_health_v11(self):
  src=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"app.py")).read()
  self.assertIn("compend-oneshot+reconcile-verify+hero-accept-v11",src)
if __name__=="__main__": unittest.main()
