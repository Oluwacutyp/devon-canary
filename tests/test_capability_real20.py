import ast, hashlib, pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / 'app.py'
TESTS = ROOT / 'tests'


class Cap20(unittest.TestCase):
    """Stale-pin guard (real20).

    Absolute app.py size ceilings in the capability tests went stale
    as features grew app.py (real17/18 ceilings failed on the
    unpatched parent), and real13's _HTML_SHELL pin went stale when
    the memory-controls UI landed. Ceilings are replaced by exact
    table/value pins plus factoring-savings invariants; this test
    keeps the stale-pin pattern from coming back.
    """

    @classmethod
    def setUpClass(cls):
        cls.src = APP.read_text()
        cls.tree = ast.parse(cls.src)

    def test_no_absolute_size_ceilings(self):
        offenders = []
        for f in sorted(TESTS.glob('test_capability_real*.py')):
            tree = ast.parse(f.read_text())
            for n in ast.walk(tree):
                if not (isinstance(n, ast.Call)
                        and isinstance(n.func, ast.Attribute)
                        and n.func.attr == 'assertLess'
                        and len(n.args) == 2
                        and isinstance(n.args[1], ast.Constant)
                        and isinstance(n.args[1].value, int)
                        and n.args[1].value > 100000):
                    continue
                # app.py ceilings only: assertLess(len(APP...),
                # <big int>). Motion/glassfx/avatar ceilings in
                # real4-11 guard lexicon files that should only
                # shrink; growth there is the regression, so
                # those stay (real21 audit).
                a0 = n.args[0]
                # fix129: app.py ceilings only -- len(src...)/
                # len(APP...); lexicon-family ceilings (real32
                # motion.py len(self.data)) guard files that
                # should only shrink and stay.
                arg = ast.dump(a0)
                if (isinstance(a0, ast.Call)
                        and isinstance(a0.func, ast.Name)
                        and a0.func.id == 'len'
                        and ("id='src'" in arg or "id='APP'" in arg
                             or 'app.py' in arg)
                        and int(f.stem.rsplit('real', 1)[1]) >= 12):
                    offenders.append('%s:%d' % (f.name, n.lineno))
        self.assertEqual(offenders, [])

    def test_no_singleton_defaults_remain(self):
        # Defaults added after real18 (delegate10/11, eval6/7,
        # brief3) reintroduced 43 literal None/False defaults;
        # real20 factored them to _N/_F. New defaults use aliases.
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

    def test_shell_pin_matches_actual(self):
        # The len/hash pinned in test_capability_real13 must match
        # the shell app.py actually serves; a stale pin fails here
        # with the actual values named.
        real13 = (TESTS / 'test_capability_real13.py').read_text()
        m = re.search(r"len\(self\.ns\['_HTML_SHELL'\]\),(\d+)\)", real13)
        h = re.search(r"sha256\(self\.ns\['_HTML_SHELL'\]\.encode\(\)\)"
                      r"\.hexdigest\(\),\s*'([0-9a-f]{64})'", real13)
        self.assertIsNotNone(m)
        self.assertIsNotNone(h)
        keep = []
        for n in self.tree.body:
            if isinstance(n, ast.FunctionDef) and n.name == '_cap13e':
                keep.append(n)
            elif isinstance(n, ast.Assign) and \
                    isinstance(n.targets[0], ast.Name) and \
                    (n.targets[0].id in ('SW_JS', '_HTML_SHELL',
                                         '_CAP16', '_CAP17',
                                         '_N', '_F', '_T')
                     or re.match(r'_CAP13_\d+$', n.targets[0].id)):
                keep.append(n)
        ns = {}
        exec(compile(ast.Module(body=keep, type_ignores=[]),
                     'app.py', 'exec'), ns)
        shell = ns['_HTML_SHELL']
        self.assertEqual(len(shell), int(m.group(1)),
                         'actual shell len %d' % len(shell))
        self.assertEqual(hashlib.sha256(shell.encode()).hexdigest(),
                         h.group(1))


if __name__ == '__main__':
    unittest.main()
