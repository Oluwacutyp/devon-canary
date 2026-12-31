import ast, base64, builtins, hashlib, json, pathlib, re, unittest
APP = pathlib.Path(__file__).resolve().parents[1] / 'app.py'
TARGETS = {"_TIME_CITIES", "_QUALIFIED_SPACE", "_AMBIG_PLACES"}

class _Stub(dict):
    def add(self, x): self[x] = 1
    def discard(self, x): self.pop(x, None)
    def __getattr__(self, name): return lambda *a, **k: None

class Cap15(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = APP.read_text()
        tree = ast.parse(cls.src)
        keep = []
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if n.name in ('_cap15d', '_cap33'):
                    keep.append(n)
                continue
            if {x.id for x in ast.walk(n) if isinstance(x, ast.Name)} & TARGETS:
                keep.append(n)
            elif isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) \
                    and n.targets[0].id in ('_CAP16', '_CAP17', '_N', '_F', '_T', '_CAP33_BLOB', '_CAP33_CACHE'):
                keep.append(n)
        assigned = {x.id for n in keep for x in ast.walk(n)
                    if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}
        imported = {a.asname or a.name.split('.')[0] for n in keep
                    for x in ast.walk(n) if isinstance(x, (ast.Import, ast.ImportFrom))
                    for a in x.names}
        ns = {x.id: _Stub() for n in keep for x in ast.walk(n)
              if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load)
              and x.id not in assigned and x.id not in imported
              and x.id not in TARGETS and not hasattr(builtins, x.id)}
        ns['re'] = re
        ns['json'] = json
        ns['base64'] = base64
        exec(compile(ast.Module(body=keep, type_ignores=[]), 'app.py', 'exec'), ns)
        cls.ns = ns

    def test_exact_dicts(self):
        self.assertEqual(len(self.ns['_TIME_CITIES']), 34902)
        self.assertEqual(len(self.ns['_QUALIFIED_SPACE']), 23705)
        self.assertEqual(len(self.ns['_AMBIG_PLACES']), 126)
        dump = json.dumps({k: sorted(self.ns[k].items()) for k in
                           ("_AMBIG_PLACES", "_QUALIFIED_SPACE", "_TIME_CITIES")},
                          ensure_ascii=False).encode()
        # key order in dump dict follows verify.py's sorted(TARGETS) insertion
        # capability-real33: pin verified old==new on landing base
        # (was stale by 2 bytes on base before this lane)
        self.assertEqual(len(dump), 3653673)
        self.assertEqual(hashlib.sha256(dump).hexdigest(),
                         '33c0848e15a615b1e47fb3258de60d05634057e8f065ba394b28835dcb3d1cfc')

    def test_decoder(self):
        d = self.ns['_cap15d']
        self.assertEqual(d(('Africa/Lagos', 'Europe/London'),
                           '0lagos\n0london\n6bridge', '000100'),
                         {'lagos': 'Africa/Lagos', 'london': 'Europe/London',
                          'londonbridge': 'Africa/Lagos'})
        long = 'x' * 40
        self.assertEqual(d(('Z',), '0' + long + 'a\n~40:b', '0000'),
                         {long + 'a': 'Z', long + 'b': 'Z'})
        # duplicate key: last value wins, first position kept (dict literal semantics)
        out = d(('A', 'B'), '0lagos\n0london\n0lagos', '000101')
        self.assertEqual(list(out.items()), [('lagos', 'B'), ('london', 'B')])
        # capability-real33: front-coded calls are now _cap33(i) blob sites
        self.assertGreaterEqual(self.src.count('_cap33('), 144)

    def test_behaviour(self):
        self.assertEqual(self.ns['_TIME_CITIES']['lagos'], 'Africa/Lagos')
        self.assertEqual(self.ns['_TIME_CITIES']['london'], 'Europe/London')
        self.assertIn('cambridge', self.ns['_AMBIG_PLACES'])

if __name__ == '__main__':
    unittest.main()
