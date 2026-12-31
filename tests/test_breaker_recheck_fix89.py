import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app, avatar
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class BreakerRecheckFix89(unittest.TestCase):
    def test_no_quadratic_lower_sweep(self):
        src=open(os.path.join(ROOT,"app.py"),encoding="utf-8").read()
        self.assertNotIn("_nk.lower()==_k.lower()",src)
    def test_snapshot_version_fresh(self):
        self.assertEqual(app._AVATAR_STATUS_SNAPSHOT["version"],avatar.VERSION)
    def test_sweep_invariant_named_abbrev_disjoint(self):
        city={k.lower() for k,v in app._TIME_CITIES.items() if "/" in str(v)}
        self.assertEqual([k for k in app._NAMED_FIXED if k.lower() in city],[])
        self.assertEqual([k for k in app._TZ_ABBREV if k.lower() in city],[])
    def test_valid_tz_samples(self):
        self.assertEqual(app._valid_tz("lagos"),"Africa/Lagos")
        self.assertEqual(app._valid_tz("EST"),"UTC-05:00")
    def test_shell_pins_not_weakened(self):
        src=open(os.path.join(ROOT,"tests","test_shell_html_fix65.py"),encoding="utf-8").read()
        self.assertIn("1_400_000",src)
    def test_verdict_ancestry_named(self):
        # fix54-88 seeds in devon-canary: 34 files; fix79 landed in
        # nomorals-2.0, not covered by this recheck.
        import glob,re
        seeds=[p for p in glob.glob(os.path.join(ROOT,"tests","test_*_fix*.py"))
               if 54<=int(re.search(r"_fix(\d+)\.py$",p).group(1))<=88]
        self.assertGreaterEqual(len(seeds),34)
if __name__=="__main__":
    unittest.main()
