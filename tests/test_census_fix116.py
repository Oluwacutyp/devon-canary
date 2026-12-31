import ast, os, pathlib, sys, tempfile, unittest
os.environ.setdefault("DEVON_MOCK", "1")
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix=".json"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
APP = pathlib.Path(__file__).resolve().parents[1] / "app.py"
class CensusFix116(unittest.TestCase):
    """fix116 census-completion closures (Merlin hardest)."""
    def test_same_zone_and_names_kept(self):
        r = app.chat("time in accra and kumasi", tz="Africa/Lagos")["reply"]
        self.assertIn("accra", r); self.assertIn("kumasi", r)
        self.assertEqual(r.count("Africa/Accra"), 1)
        r = app.chat("time in lagos and abuja and ibadan",
                     tz="Africa/Lagos")["reply"]
        for n in ("lagos", "abuja", "ibadan"):
            self.assertIn(n, r)
        self.assertEqual(r.count("Africa/Lagos"), 1)
        r = app.chat("accra and kumasi time", tz="Africa/Lagos")["reply"]
        self.assertIn("kumasi", r)
    def test_mixed_and_unknown_unchanged(self):
        r = app.chat("time in lagos and london", tz="Africa/Lagos")["reply"]
        self.assertIn("ambiguous", r)
        r = app.chat("time in accra and unknownville",
                     tz="Africa/Lagos")["reply"]
        self.assertIn("unknownville", r)
        self.assertIn("Africa/Accra", r)
    def test_no_literal_singleton_defaults(self):
        tree = ast.parse(APP.read_text()); left = []
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                              ast.Lambda)):
                for d in list(n.args.defaults) + \
                        [x for x in n.args.kw_defaults if x]:
                    if isinstance(d, ast.Constant) and \
                            type(d.value) in (type(None), bool):
                        left.append(d.lineno)
        self.assertEqual(left, [])
    def test_callauth_anchor_once(self):
        self.assertEqual(
            APP.read_text().count('_callauth = _LazyModule("callauth")'), 1)
if __name__ == "__main__":
    unittest.main()
