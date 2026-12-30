import os, subprocess, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import app
class DoorsTimeoutFix38(unittest.TestCase):
    def test_index_covers_all_alts(self):
        idx=app._deck_index()
        for d in range(67,81):
            for s in "ABC":
                self.assertIn(f"_D{d}_ALT_{s}", idx)
    def test_alias_sets_shared(self):
        for d in range(70,81):
            a=app._alt_set(getattr(app,f"_D{d}_ALT_A"))
            self.assertTrue(a is app._alt_set(getattr(app,f"_D{d}_ALT_B")))
            self.assertTrue(a is app._alt_set(getattr(app,f"_D{d}_ALT_C")))
    def test_prefix_literal_alts_exact(self):
        for d in (68,69):
            a=app._alt_set(getattr(app,f"_D{d}_ALT_A"))
            self.assertTrue(a == app._alt_set(getattr(app,f"_D{d}_ALT_B")))
            self.assertTrue(a == app._alt_set(getattr(app,f"_D{d}_ALT_C")))
    def test_reserved_membership(self):
        self.assertTrue("frankalmoign" in app._FACET_RESERVED)
        self.assertFalse("acme" in app._FACET_RESERVED)
        self.assertFalse("gala" in app._FACET_RESERVED)
    def test_fresh_process_no_deck_import(self):
        code=("import os,sys,tempfile;"
              "os.environ['DEVON_MOCK']='1';"
              "os.environ['DEVON_HOME']=tempfile.mktemp(suffix='.json');"
              "import app;"
              "sid=app.chat('my name is Ada')['state']['session'];"
              "r=app.chat('emolument acme 4000',sid);"
              "assert r['tool']=='doors60.emolument',r['tool'];"
              "assert 'lexicon_deck' not in sys.modules;"
              "assert 'lexicon_deck80' not in sys.modules;"
              "print('fresh-ok')")
        env={k:v for k,v in os.environ.items()
             if k in ("PATH","HOME","DEVON_MOCK")}
        out=subprocess.run([sys.executable,"-W","ignore","-c",code],
                           cwd=ROOT,env=env,capture_output=True,
                           text=True,timeout=120)
        self.assertEqual(out.returncode,0,out.stderr[-500:])
        self.assertIn("fresh-ok",out.stdout)
if __name__=="__main__": unittest.main()
