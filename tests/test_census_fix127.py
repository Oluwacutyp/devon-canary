import ast, collections, os, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]

class CensusFix127(unittest.TestCase):
    def test_cap17_no_dead_or_single_use_entries(self):
        src = (ROOT / 'app.py').read_text()
        tree = ast.parse(src)
        cap = None
        for n in tree.body:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 \
                    and isinstance(n.targets[0], ast.Name) \
                    and n.targets[0].id == '_CAP17':
                cap = ast.literal_eval(n.value)
        self.assertIsNotNone(cap)
        uses = collections.Counter()
        for n in ast.walk(tree):
            if isinstance(n, ast.Subscript) \
                    and isinstance(n.value, ast.Name) \
                    and n.value.id == '_CAP17' \
                    and isinstance(n.slice, ast.Constant):
                uses[n.slice.value] += 1
        # fix127: 11 dead + 3 single-use entries removed/inlined
        self.assertEqual(len(cap), 282)
        self.assertEqual(set(uses), set(range(len(cap))))
        self.assertTrue(all(c >= 2 for c in uses.values()))
        self.assertEqual(sum(uses.values()), 958)
        for s in ('Washington, DC or Washington state',
                  'the USA spans several timezones'):
            self.assertIn(s, src)
            self.assertNotIn(s, cap)

    def test_capability_treadmill_resolvers_present(self):
        # real27 xz-table respelling must be resolved, not skipped
        for fn in ('test_capability_real4.py',
                   'test_capability_real5.py'):
            text = (ROOT / 'tests' / fn).read_text()
            self.assertIn('_CAP27_BLOB', text, fn)
            self.assertIn('_cap27', text, fn)
        text22 = (ROOT / 'tests' /
                  'test_capability_real22.py').read_text()
        for fn in ('test_capability_real31.py',
                   'test_capability_real33.py',
                   'test_census_fix126.py'):
            self.assertIn(fn, text22)

if __name__ == '__main__':
    unittest.main()
