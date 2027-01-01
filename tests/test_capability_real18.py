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
        # 363/37 at real18 landing + 65/4 factored by real20 from
        # defaults added since (delegate10-12, eval6/7, brief3).
        # fix129: +7 sites since real20 (fix125 surfaces etc)
        # +2 fix129 operator surface/route = 459.
        # fix138: +5 _N sites in fix133-137 layers, +7 factored
        # singleton defaults (fix133/134 _via/_finish, fix135
        # fresh_at) = 471; _F +2 fix133-137 layers +1 fix134
        # anon default factored = 52.
        # fix154 census: +3 _N sites in fix147-153 layers = 474.
        self.assertEqual(self.uses['_N'], 474)
        self.assertEqual(self.uses['_F'], 52)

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

    def test_alias_savings(self):
        # Each _N/_F ref is 2 chars vs None/False at the site; the
        # alias definitions cost a few bytes once. Absolute app.py
        # ceilings went stale with feature growth (real20).
        saved = self.uses['_N'] * (len('None') - 2) + \
            self.uses['_F'] * (len('False') - 2)
        self.assertGreater(saved, len('_N=None;_F=False;_T=True'))

if __name__ == '__main__':
    unittest.main()
