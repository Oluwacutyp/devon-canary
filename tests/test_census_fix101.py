import ast, pathlib, unittest
APP = pathlib.Path(__file__).resolve().parents[1] / 'app.py'

class CensusFix101(unittest.TestCase):
    """fix101: capability18/20 singleton-default regrowth closed.

    Defaults added by eval-schedule / delegate13 / brief layers
    reintroduced literal None/False defaults (24 at fix100 head),
    failing capability_real18/20. They must use the _N/_F aliases
    like every earlier default; behaviour identical (same objects).
    Census tail/timeout verdicts are in the operator report.
    """
    @classmethod
    def setUpClass(cls):
        cls.tree = ast.parse(APP.read_text())

    def test_no_literal_singleton_defaults(self):
        left = []
        for n in ast.walk(self.tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                              ast.Lambda)):
                for d in list(n.args.defaults) + \
                        [x for x in n.args.kw_defaults if x]:
                    if isinstance(d, ast.Constant) and \
                            type(d.value) in (type(None), bool):
                        left.append(d.lineno)
        self.assertEqual(left, [])

    def test_aliases_defined_once(self):
        defs = [n for n in self.tree.body
                if isinstance(n, ast.Assign)
                and len(n.targets) == 1
                and isinstance(n.targets[0], ast.Name)
                and n.targets[0].id in ('_N', '_F', '_T')]
        self.assertEqual(len(defs), 3)

if __name__ == '__main__':
    unittest.main()
