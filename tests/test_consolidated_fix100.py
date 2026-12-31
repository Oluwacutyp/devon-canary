import glob, os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
os.environ.setdefault("DEVON_MOCK", "1")
import app, conftest

class ConsolidatedFix100(unittest.TestCase):
    def test_authority_token_kwarg_reaches_gate(self):
        # Empty token must hit the fb7 gate (ValueError), not
        # TypeError from delegate9/10 dropping token=.
        me = {"browser": {"pending": []}}
        home = {"scopes": {"owner": me}}
        old = (app.load_home, app.save_home, app.scope_of)
        app.load_home = lambda: home
        app.save_home = lambda h: None
        app.scope_of = lambda s, k: ("owner", True)
        try:
            with self.assertRaises(ValueError):
                app.authority_action("confirm", ref="confirm-x",
                                     token="")
        finally:
            app.load_home, app.save_home, app.scope_of = old
    def test_registry62_exact(self):
        self.assertEqual(sum(len(v) for v in
                             conftest.RESIDUALS.values()), 17)
    def test_census_tree_floor(self):
        self.assertGreaterEqual(
            len(glob.glob(os.path.join(ROOT, "tests",
                                       "test_*.py"))), 85)
if __name__ == "__main__":
    unittest.main()
