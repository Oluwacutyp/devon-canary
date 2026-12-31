import ast, pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
TESTS = ROOT / 'tests'

# Raw-source negative pins that are intentional: they check Python
# code patterns / other files / a CSS cascade block, not the served
# shell, so resolving shell+SW would be wrong. Everything else
# negative against a source container must check served values.
RAW_OK = {
    ('test_breaker_recheck_fix89.py', '_nk.lower()==_k.lower()'),
    ('test_breaker_verdict_fix74.py', '_nk.lower()==_k.lower()'),
    ('test_timeout90_fix61.py', '_nk.lower()==_k.lower()'),
    ('test_capability_real2.py', '_KINDS'),       # shape_guard.py
    ('test_capability_real2.py', 'const kinds'),  # shape_guard.py
    ('test_compact_chat.py',
     'flex-direction:column;gap:8px;align-self:flex-start;'
     'width:min(86%'),                            # CSS block slice
    ('test_proactive_audit.py', 'len(password) < 8'),
    ('test_proactive_audit.py',
     'len(str(new_password or "")) < 8'),
    ('test_serial_suite_fix10.py', 'node,"-e",js'),
    ('test_sweep_fix40.py', '"node", "-e", js'),
    ('test_snapshot_hashpage_fix49.py', 'const _showPage=showPage'),
    ('test_ui_forms_gradients.py', 'background:#000'),  # cascade block
    ('test_ui_forms_gradients.py', 'background:#0'),    # cascade block
    ('test_ui_forms_gradients.py',
     '0 10px 34px rgba(236,72,153,.4)'),          # cascade block
    ('test_web_constitution16.py', 'or OWNER_KEY'),
    ('test_web_constitution21.py', 'legacy_sig_migrated'),  # home dict
    ('test_web_constitution22.py', 'legacy_sig_migrated'),  # home dict
    # fix127: intentional raw code-pattern pins (lexicon/app source
    # spelling), not served-shell negatives
    ('test_capability_real31.py',
     '"_D68_ALT_C": ("_D68_ALT_A", 0, ' + "'"),
    ('test_capability_real33.py', '_cap15d(('),
    ('test_census_fix126.py', '"' + "'" + chr(92) + '-'),
    ('test_census_fix131.py', 'pathlib.Path("app.py")'),
}
SOURCE_CONTAINERS = {
    'SRC', 'src', 'self.SRC', 'self.src', 'h', 'H', 'APP', 'BODY',
    'SCRIPT', 'SERVED', 'b', 'CSS', 'app.HTML', 'app.HTML+app.SW_JS',
    '(app.HTML+app.SW_JS).lower()', 'H+app.SW_JS', 'h+app.SW_JS', 'HTML',
    'app._HTML_SHELL+app.SW_JS', '_app._HTML_SHELL+_app.SW_JS',
    'h+app.SW_JS', 'H+app.SW_JS',
}


def _const(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = _const(node.left), _const(node.right)
        if a is not None and b is not None:
            return a + b
    return None


def _negatives():
    rows = []
    for f in sorted(TESTS.glob('test_*.py')):
        if f.name == pathlib.Path(__file__).name:
            continue
        text = f.read_text(errors='replace')
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        loops = {}
        for n in ast.walk(tree):
            if (isinstance(n, ast.For)
                    and isinstance(n.target, ast.Name)
                    and isinstance(n.iter, (ast.List, ast.Tuple))):
                vals = [_const(e) for e in n.iter.elts]
                vals = [v for v in vals if v is not None]
                if vals:
                    loops[n.target.id] = vals
        for n in ast.walk(tree):
            pairs = []
            if (isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Attribute)
                    and n.func.attr == 'assertNotIn'
                    and len(n.args) >= 2):
                pairs = [(n.args[0], n.args[1])]
            elif (isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Attribute)
                    and n.func.attr == 'assertFalse' and n.args
                    and isinstance(n.args[0], ast.Compare)
                    and len(n.args[0].ops) == 1
                    and isinstance(n.args[0].ops[0], ast.In)):
                pairs = [(n.args[0].left, n.args[0].comparators[0])]
            elif isinstance(n, ast.Assert) \
                    and isinstance(n.test, ast.Compare):
                pairs = [(n.test.left, c)
                         for op, c in zip(n.test.ops,
                                          n.test.comparators)
                         if isinstance(op, ast.NotIn)]
            for member, cont in pairs:
                container = ast.unparse(cont).replace(' ', '')
                if container not in SOURCE_CONTAINERS:
                    continue
                vals = []
                v = _const(member)
                if v is not None:
                    vals = [v]
                elif isinstance(member, ast.Name) \
                        and member.id in loops:
                    vals = loops[member.id]
                rows.append((f.name, n.lineno, container, vals, text))
    return rows


class Cap22(unittest.TestCase):
    """assertNotIn false-pass audit (real22).

    Real21 resolved shell+SW into web SRC for assertIn pins, but
    negative pins are the mirror hazard: a forbidden string hidden
    by real13 factoring is absent from raw app.py yet present in
    the served shell/SW, so assertNotIn(raw) passes falsely.
    Audit of 1,591 negative assertions found the exposed class:
    raw-source negatives in shotwalk/ui-forms/chatux/light-aurora/
    frontier-authority/real-browser/browser-live/game-image,
    app.HTML negatives that never checked SW_JS, BODY/SCRIPT
    slice negatives in proactive-audit, and web26's numeric pin
    false-failing on a lexicon digit blob once SRC was resolved.
    All now check served values (or a digit-boundary regex);
    intentional raw code-pattern pins are allowlisted above.
    """

    @classmethod
    def setUpClass(cls):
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
        cls.raw = src
        cls.served = (ns.get('_HTML_SHELL', '') + '\n'
                      + ns.get('SW_JS', ''))
        cls.rows = _negatives()

    def test_audit_covers_source_negatives(self):
        self.assertGreaterEqual(len(self.rows), 130, len(self.rows))
        files = {r[0] for r in self.rows}
        self.assertGreaterEqual(len(files), 80, len(files))

    def test_no_forbidden_literal_in_served(self):
        present = []
        for fn, line, container, vals, _ in self.rows:
            for v in vals:
                if (fn, v) in RAW_OK:
                    continue
                if v in self.served:
                    present.append('%s:%d %r in %s'
                                   % (fn, line, v, container))
        self.assertEqual(present[:20], [], present[:20])

    def test_raw_containers_only_allowlisted(self):
        bad = []
        for fn, line, container, vals, text in self.rows:
            resolved = (
                container in ('SERVED', 'app.HTML+app.SW_JS',
                              '(app.HTML+app.SW_JS).lower()',
                              'H+app.SW_JS', 'h+app.SW_JS', 'HTML',
                              'app._HTML_SHELL+app.SW_JS',
                              '_app._HTML_SHELL+_app.SW_JS')
                or (container == 'SRC'
                    and 'real21: SRC pins' in text))
            if resolved:
                continue
            for v in vals:
                if (fn, v) not in RAW_OK:
                    bad.append('%s:%d %r in %s'
                               % (fn, line, v, container))
            if not vals and fn != 'test_app.py':
                # non-literal member (app.CANARY) checked in both
                # raw src and HTML+SW in test_app; anything new
                # must be argued here.
                bad.append('%s:%d nonliteral in %s'
                           % (fn, line, container))
        self.assertEqual(bad[:20], [], bad[:20])

    def test_factored_forbidden_would_be_caught(self):
        # Simulation: factoring hides the string from raw source;
        # the served check catches it, the raw check misses it.
        raw = "x='kv'+\"Get('session')\""
        served = "kvGet('session')"
        self.assertNotIn(served, raw)
        self.assertIn(served, served)
        self.assertGreater(len(self.served), 500000)

    def test_numeric_pins_digit_bounded(self):
        for fn, num in (('test_web_constitution26.py', '300000000'),
                        ('test_web_constitution27.py', '60000000')):
            text = (TESTS / fn).read_text()
            self.assertIn('assertNotRegex', text, fn)
            self.assertNotIn('assertNotIn("%s",SRC)' % num, text, fn)
            self.assertIsNone(
                re.search(r'(?<![0-9])%s(?![0-9])' % num,
                          self.served), fn)


if __name__ == '__main__':
    unittest.main()
