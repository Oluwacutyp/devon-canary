import ast, collections, hashlib, json, pathlib, unittest
APP = pathlib.Path(__file__).resolve().parents[1] / 'app.py'

class Cap16(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = APP.read_text()
        cls.tree = ast.parse(cls.src)
        cls.cap = None
        cls.cap_line = None
        for n in cls.tree.body:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 \
                    and isinstance(n.targets[0], ast.Name) \
                    and n.targets[0].id == '_CAP16':
                cls.cap = ast.literal_eval(n.value)
                cls.cap_line = n.lineno
        cls.uses = collections.Counter()
        cls.first_use = None
        for n in ast.walk(cls.tree):
            if isinstance(n, ast.Subscript) \
                    and isinstance(n.value, ast.Name) \
                    and n.value.id == '_CAP16' \
                    and isinstance(n.slice, ast.Constant):
                cls.uses[n.slice.value] += 1
                if cls.first_use is None or n.lineno < cls.first_use:
                    cls.first_use = n.lineno

    def test_exact_table(self):
        self.assertIsNotNone(self.cap)
        self.assertEqual(len(self.cap), 204)
        self.assertEqual(len(set(self.cap)), 204)
        self.assertTrue(all(isinstance(v, str) and len(v) >= 40
                            for v in self.cap))
        dump = json.dumps(list(self.cap), ensure_ascii=False).encode()
        self.assertEqual(len(dump), 45995)
        self.assertEqual(hashlib.sha256(dump).hexdigest(),
                         '672f64a040aa31f29e69408879479259916af2a814c26b61870b76e889761749')

    def test_every_entry_used_at_least_twice(self):
        self.assertEqual(set(self.uses), set(range(len(self.cap))))
        self.assertEqual(sum(self.uses.values()), 951)
        self.assertTrue(all(c >= 2 for c in self.uses.values()))
        # defined before any use (default-arg safety)
        self.assertLess(self.cap_line, self.first_use)

    def test_behaviour_and_savings(self):
        self.assertIn('Refused: amount must be positive, no minus sign.',
                      self.cap)
        self.assertTrue(any(v.startswith('(?i)(?:my riverside house')
                            for v in self.cap))
        # Factoring still pays: unfolded literals at every use site
        # would cost more than the table plus _CAP16[i] refs.
        # (Absolute size ceilings went stale with feature growth.)
        unfolded = sum(len(repr(self.cap[i])) * c
                       for i, c in self.uses.items())
        factored = sum(len(repr(v)) for v in self.cap) + \
            sum(len('_CAP16[%d]' % i) * c for i, c in self.uses.items())
        self.assertLess(factored, unfolded)

if __name__ == '__main__':
    unittest.main()
