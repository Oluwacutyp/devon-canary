import ast, collections, hashlib, json, pathlib, unittest
APP = pathlib.Path(__file__).resolve().parents[1] / 'app.py'

class Cap17(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = APP.read_text()
        cls.tree = ast.parse(cls.src)
        cls.cap = None
        cls.cap_line = None
        for n in cls.tree.body:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 \
                    and isinstance(n.targets[0], ast.Name) \
                    and n.targets[0].id == '_CAP17':
                cls.cap = ast.literal_eval(n.value)
                cls.cap_line = n.lineno
        cls.uses = collections.Counter()
        cls.first_use = None
        for n in ast.walk(cls.tree):
            if isinstance(n, ast.Subscript) \
                    and isinstance(n.value, ast.Name) \
                    and n.value.id == '_CAP17' \
                    and isinstance(n.slice, ast.Constant):
                cls.uses[n.slice.value] += 1
                if cls.first_use is None or n.lineno < cls.first_use:
                    cls.first_use = n.lineno

    def test_exact_table(self):
        self.assertIsNotNone(self.cap)
        self.assertEqual(len(self.cap), 296)
        self.assertEqual(len(set(self.cap)), 296)
        self.assertTrue(all(isinstance(v, str) and len(v) >= 16
                            for v in self.cap))
        dump = json.dumps(list(self.cap), ensure_ascii=False).encode()
        self.assertEqual(len(dump), 11973)
        self.assertEqual(hashlib.sha256(dump).hexdigest(), 'c10fd112c6f2e5e000de9df20a1eea458bafd3a179ddb5cfaeac5109f7203fda')

    def test_every_entry_used_at_least_twice(self):
        self.assertEqual(set(self.uses), set(range(len(self.cap))))
        self.assertEqual(sum(self.uses.values()), 2461)
        self.assertTrue(all(c >= 2 for c in self.uses.values()))
        self.assertLess(self.cap_line, self.first_use)

    def test_behaviour_and_savings(self):
        self.assertIn('spans multiple time zones', self.cap)
        self.assertIn('America/New_York', self.cap)
        unfolded = sum(len(repr(self.cap[i])) * c
                       for i, c in self.uses.items())
        factored = sum(len(repr(v)) for v in self.cap) + \
            sum(len('_CAP17[%d]' % i) * c for i, c in self.uses.items())
        self.assertLess(factored, unfolded)

if __name__ == '__main__':
    unittest.main()
