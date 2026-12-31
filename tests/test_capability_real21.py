import ast, pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
TESTS = ROOT / 'tests'


class Cap21(unittest.TestCase):
    """Other-family pin audit guard (real21).

    Real20 removed absolute size ceilings from the capability
    tests. Auditing the other 466 test files found the same
    stale-by-construction pattern in version pins: every honesty
    bump rewrote the exact pin in 14 test_honesty files, and
    contentauth-v46 was exact-pinned in 61 web-constitution
    files, so one bump meant 61 mechanical edits. Exact pins only
    fail on a bump; they do not protect against regression. They
    are now floor invariants (version present, generation at
    least the pinned floor), which still fail on removal,
    rename, or downgrade, and survive future bumps untouched.

    Intentional pins left alone: test_lazy_lexicon's 10MB app.py
    ceiling (the lean-import guard itself, ~3.1MB headroom),
    exact content hashes in the capability tests, and
    single-file version pins owned by their own lane.
    """

    def _scan(self, pattern):
        rx = re.compile(pattern)
        return [f.name for f in sorted(TESTS.glob('test_*.py'))
                if f.name != pathlib.Path(__file__).name
                and rx.search(f.read_text(errors='replace'))]

    def test_no_exact_honesty_version_pin(self):
        self.assertEqual(
            self._scan(r'assertEqual\(honesty\.VERSION,\s*'
                       r'"honesty-v\d+"\)'), [])

    def test_no_exact_contentauth_version_pin(self):
        self.assertEqual(
            self._scan(r'assertIn\("contentauth-v\d+",\s*SRC\)'), [])

    def test_floor_invariants_present(self):
        honesty = self._scan(r'honesty\.VERSION\.rsplit')
        contentauth = self._scan(r'contentauth-v\(\\d\+\)')
        self.assertGreaterEqual(len(honesty), 16, honesty)
        self.assertGreaterEqual(len(contentauth), 61, contentauth)

    def test_src_pins_resolve_against_served_shell(self):
        # 1,141 of 9,084 SRC string pins in 55 web files were
        # stale: real13 factored the shell/SW into _cap13e joins,
        # so the pinned strings no longer appear literally in
        # app.py source, though they are in the served values.
        # Web tests now resolve _HTML_SHELL/SW_JS into SRC; this
        # audit proves every SRC pin is present in resolved SRC.
        src = (ROOT / 'app.py').read_text()
        tree = ast.parse(src)
        keep = [n for n in tree.body
                if (isinstance(n, ast.FunctionDef)
                    and n.name == '_cap13e')
                or (isinstance(n, ast.Assign)
                    and isinstance(n.targets[0], ast.Name)
                    and (n.targets[0].id in
                         ('SW_JS', '_HTML_SHELL', '_CAP16',
                          '_CAP17', '_N', '_F', '_T')
                         or re.match(r'_CAP13_\d+$',
                                     n.targets[0].id)))]
        ns = {}
        exec(compile(ast.Module(body=keep, type_ignores=[]),
                     'app', 'exec'), ns)
        resolved = (src + '\n' + ns.get('_HTML_SHELL', '')
                    + '\n' + ns.get('SW_JS', ''))
        missing = []
        for f in sorted(TESTS.glob('test_*.py')):
            if f.name == pathlib.Path(__file__).name:
                continue
            try:
                t = ast.parse(f.read_text(errors='replace'))
            except SyntaxError:
                continue
            for n in ast.walk(t):
                if (isinstance(n, ast.Call)
                        and isinstance(n.func, ast.Attribute)
                        and n.func.attr == 'assertIn'
                        and len(n.args) > 1
                        and isinstance(n.args[0], ast.Constant)
                        and isinstance(n.args[0].value, str)
                        and isinstance(n.args[1], ast.Name)
                        and n.args[1].id == 'SRC'
                        and n.args[0].value not in resolved):
                    missing.append('%s:%d' % (f.name, n.lineno))
        self.assertEqual(missing[:20], [], missing[:20])
        resolvers = self._scan(r'real21: SRC pins')
        self.assertGreaterEqual(len(resolvers), 90, resolvers)

    def test_only_intentional_size_ceiling_remains(self):
        # The getsize ceiling outside capability tests is the
        # lazy-lexicon lean guard; real24-29/31 ceilings guard
        # lexicon/facet files that should only shrink
        # (fix129 named intentional); any new one must be
        # argued here.
        self.assertEqual(self._scan(r'os\.path\.getsize'),
                         ['test_capability_real24.py',
                          'test_capability_real25.py',
                          'test_capability_real26.py',
                          'test_capability_real27.py',
                          'test_capability_real28.py',
                          'test_capability_real29.py',
                          'test_capability_real31.py',
                          'test_lazy_lexicon.py'])


if __name__ == '__main__':
    unittest.main()
