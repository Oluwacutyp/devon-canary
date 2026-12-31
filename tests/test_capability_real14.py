import ast, hashlib, json, pathlib, re, unittest
APP = pathlib.Path(__file__).resolve().parents[1] / 'app.py'
NAME = re.compile(r"(_GREET|_BRIEF|_HIJ)(\d*|_RE)$")

class Stub:
    def __init__(self, pattern):
        self.pattern = pattern

class Cap14(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = APP.read_text()
        tree = ast.parse(cls.src)
        keep = []
        for n in tree.body:
            if isinstance(n, ast.FunctionDef) and n.name in ('_cap14w', '_cap34'):
                keep.append(n)
            elif isinstance(n, ast.Assign) and len(n.targets) == 1 \
                    and isinstance(n.targets[0], ast.Name) and NAME.match(n.targets[0].id):
                keep.append(n)
            elif isinstance(n, ast.Assign) and len(n.targets) == 1 \
                    and isinstance(n.targets[0], ast.Name) \
                    and n.targets[0].id in ('_CAP16', '_CAP17', '_N', '_F', '_T', '_CAP34_BLOB', '_CAP34_CACHE'):
                keep.append(n)
        import base64 as _b64; cls.ns = {'re': re, '_lazy_re': Stub, 'base64': _b64, 'json': json}
        exec(compile(ast.Module(body=keep, type_ignores=[]), 'app.py', 'exec'), cls.ns)

    def test_exact_values(self):
        out = {}
        for k, v in self.ns.items():
            if k in ('re', '_lazy_re', '_cap14w', '__builtins__',
                         '_CAP16', '_CAP17', '_N', '_F', '_T', '_cap34', '_CAP34_BLOB', '_CAP34_CACHE', 'json', 'base64'):
                continue
            if isinstance(v, Stub):
                out[k] = ('pattern', v.pattern)
            elif isinstance(v, set):
                out[k] = ('set', sorted(v))
            else:
                out[k] = ('list', list(v))
        dump = json.dumps(out, sort_keys=True, ensure_ascii=False).encode()
        self.assertEqual(len(dump), 293576)
        self.assertEqual(hashlib.sha256(dump).hexdigest(),
                         '1ef97260450b8da9f6bfa10d3add6d11c3e9e0795b3baab12b019acae2089bcc')
        self.assertEqual(len(self.ns['_GREET_RE'].pattern), 119143)
        self.assertEqual(hashlib.sha256(self.ns['_GREET_RE'].pattern.encode()).hexdigest(),
                         '244ea61c766872e00d46ec395f754c499997139ccf6d72def463267074129723')
        self.assertEqual(len(self.ns['_BRIEF_RE'].pattern), 112458)
        self.assertEqual(hashlib.sha256(self.ns['_BRIEF_RE'].pattern.encode()).hexdigest(),
                         '081687b688bd59170eebdb6f95c77601e6033f20308ef97fcc14027e66c5c381')

    def test_decoder(self):
        w = self.ns['_cap14w']
        self.assertEqual(w('0hello devon\n6there\n0brief me'),
                         ['hello devon', 'hello there', 'brief me'])
        long = 'x' * 40
        self.assertEqual(w('0' + long + 'a\n~40:b'), [long + 'a', long + 'b'])
        self.assertGreaterEqual(self.src.count('_cap14w('), 206)

    def test_behaviour_and_size(self):
        greet = re.compile(self.ns['_GREET_RE'].pattern, re.I)
        brief = re.compile(self.ns['_BRIEF_RE'].pattern, re.I)
        self.assertTrue(greet.fullmatch('hello devon'))
        self.assertTrue(greet.fullmatch('good morning'))
        self.assertFalse(greet.fullmatch('xyzzy plugh'))
        self.assertTrue(brief.fullmatch('brief me'))
        self.assertFalse(brief.fullmatch('xyzzy plugh'))

if __name__ == '__main__':
    unittest.main()
