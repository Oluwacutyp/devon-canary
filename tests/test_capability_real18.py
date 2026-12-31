import ast, collections, pathlib, unittest
APP = pathlib.Path(__file__).resolve().parents[1] / 'app.py'

class Cap18(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = APP.read_text()
        cls.tree = ast.parse(cls.src)
        cls.aliases = {}
        cls.alias_line = None
        for n in cls.tree.body:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 \
                    and isinstance(n.targets[0], ast.Name) \
                    and n.targets[0].id in ('_N', '_F', '_T'):
                cls.aliases[n.targets[0].id] = ast.literal_eval(n.value)
                cls.alias_line = n.lineno
        cls.uses = collections.Counter()
        cls.first_use = None
        for n in ast.walk(cls.tree):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) \
                    and n.id in ('_N', '_F'):
                cls.uses[n.id] += 1
                if cls.first_use is None or n.lineno < cls.first_use:
                    cls.first_use = n.lineno

    def test_aliases_are_singletons(self):
        self.assertIs(self.aliases['_N'], None)
        self.assertIs(self.aliases['_F'], False)
        self.assertIs(self.aliases['_T'], True)
        self.assertLess(self.alias_line, self.first_use)

    def test_use_counts(self):
        # _N/_F are never bound anywhere else in app.py, so every
        # Load is a factored class/default site. (_T also names a
        # nested parser class, so it is not counted this way.)
        self.assertEqual(self.uses['_N'], 363)
        self.assertEqual(self.uses['_F'], 37)

    def test_no_singleton_defaults_remain(self):
        left = 0
        for n in ast.walk(self.tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                              ast.Lambda)):
                for d in list(n.args.defaults) + \
                        [x for x in n.args.kw_defaults if x]:
                    if isinstance(d, ast.Constant) and \
                            (d.value is None or d.value is False
                             or d.value is True):
                        left += 1
        self.assertEqual(left, 0)

    def test_size(self):
        self.assertLess(len(self.src.encode()), 6799403)

if __name__ == '__main__':
    unittest.main()
