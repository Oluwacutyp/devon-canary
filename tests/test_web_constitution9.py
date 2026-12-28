import os, re, shutil, subprocess, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
def helpers_js():
 a=app.HTML.index("let _compEndAt="); b=app.HTML.index('document.addEventListener("compositionend"')
 nt=[l for l in app.HTML.splitlines() if l.startswith("const normTitle=")][0]
 return app.HTML[a:b]+nt
class Web9(unittest.TestCase):
 def test_helpers_executed_in_node(self):
  node=shutil.which("node")
  if not node: self.skipTest("node unavailable")
  js=helpers_js()+"""
const assert=require("assert");
assert.strictEqual(imeKey({isComposing:true}),true);
assert.strictEqual(imeKey({keyCode:229}),true);
assert.strictEqual(imeKey({keyCode:13}),false);
assert.strictEqual(imeKey(null),false);
assert.strictEqual(normTitle("  a   b\\n c "),"a b c");
assert.strictEqual(normTitle("x".repeat(120)).length,90);
assert.strictEqual([...normTitle("a".repeat(89)+"😀b")].length,90);
assert.strictEqual([...normTitle("😀".repeat(46))].length,46);
assert.strictEqual(normTitle(""),"");
console.log("helpers-ok");"""
  r=subprocess.run([node,"-e",js],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr); self.assertIn("helpers-ok",r.stdout)
 def test_no_raw_iscomposing_guards(self):
  self.assertEqual(app.HTML.count("!e.isComposing"),1)  # compend-clear listener only
  self.assertGreaterEqual(app.HTML.count("!imeKey(e)"),8)
 def test_save_refocus(self):
  self.assertIn("!aw.away&&document.activeElement===document.body)sv.focus()",app.HTML)
  self.assertIn('sv.dataset.saved="1";sv.disabled=false',app.HTML)
 def test_artgo_timeout_reconcile(self):
  self.assertIn("may have landed — checking",app.HTML)
  self.assertIn("const ok=await refreshState()",app.HTML)
 def test_rename_norm_and_notice(self):
  self.assertIn("const nt=normTitle(t)",app.HTML)
  self.assertIn("Title trimmed to 90 characters.",app.HTML)
  self.assertIn("if(ok&&over)toast",app.HTML)
  self.assertIn("already at the 90-character limit",app.HTML)
 def test_focusr_pointer_guard(self):
  self.assertIn('document.addEventListener("pointerdown",onSetPtr)',app.HTML)
  self.assertIn('document.removeEventListener("pointerdown",onSetPtr)',app.HTML)
 def test_globalsearch_esc_clears_timer(self):
  self.assertIn("searchSeq++;clearTimeout(searchTimer)",app.HTML)
 def test_hero_default_not_draft(self):
  self.assertIn('hv===(hj.defaultValue||"").trim()',app.HTML)
  self.assertIn("ex.includes(hv)",app.HTML)
 def test_health_v9(self):
  src=open(os.path.join(os.path.dirname(os.path.dirname(
      os.path.abspath(__file__))))+"/app.py").read()
  self.assertIn("ime229+focus-honesty-v9",src)
if __name__=="__main__": unittest.main()
