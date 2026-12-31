"""capability-real19: isolated-exec harness audit.

Real16/17/18 factored repeated literals/singletons in app.py into
module-level aliases (_CAP16, _CAP17, _N, _F, _T). Four tests exec an
isolated slice of app.py (real12/13/14/15); real17 added a _CAP17 keep
to three of them, real14 kept none, and none kept _CAP16/_N/_F/_T, so
any kept statement referencing those aliases would NameError in
isolation while importing fine. This audit is static (AST only, the
slice is never exec'd here): it pins the exec-harness set, requires
every harness to keep all alias definitions, and proves each kept
slice has no exec-time load that is neither defined in the slice,
provided by the harness, nor a builtin.
"""
import ast, builtins, pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
ALIASES = ('_CAP16', '_CAP17', '_N', '_F', '_T')
HARNESSES = ('test_capability_real12.py', 'test_capability_real13.py',
             'test_capability_real14.py', 'test_capability_real15.py',
             'test_capability_real20.py',  # real20 shell-pin slice
             'test_capability_real21.py')  # fix101: real21 landed


def exec_loads(node):
    """Names loaded when `node` executes at module level.

    Function/lambda bodies do not run; their defaults/decorators do.
    Class bodies do run.
    """
    out = []

    def visit(n):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in n.decorator_list:
                visit(d)
            for d in list(n.args.defaults) + [d for d in n.args.kw_defaults if d]:
                visit(d)
            return
        if isinstance(n, ast.Lambda):
            for d in list(n.args.defaults) + [d for d in n.args.kw_defaults if d]:
                visit(d)
            return
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            out.append((n.lineno, n.id))
        for c in ast.iter_child_nodes(n):
            visit(c)

    visit(node)
    return out


def stores(node):
    """Every name bound anywhere in `node` outside nested function bodies
    (comprehension/loop targets included; they bind before use)."""
    out = set()

    def visit(n):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
            if isinstance(n, ast.ClassDef):
                for s in n.body:
                    visit(s)
            return
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            out.add(n.id)
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                out.add(a.asname or a.name.split('.')[0])
        for c in ast.iter_child_nodes(n):
            visit(c)

    visit(node)
    return out


def keeps(tree):
    """Replicate each harness's keep filter (with the alias keeps)."""
    out = {}
    k = []
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name in ('_cap12w','_cap34'):
            k.append(n)
        elif isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and (
                re.match(r'_(FALL|AMBIG|REFUSE)\d+$', n.targets[0].id)
                or n.targets[0].id in ALIASES + ('_CAP34_BLOB','_CAP34_CACHE')):
            k.append(n)
        elif isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) \
                and isinstance(n.value.func, ast.Attribute) \
                and isinstance(n.value.func.value, ast.Name) \
                and re.match(r'_(FALL|AMBIG|REFUSE)\d+$', n.value.func.value.id):
            k.append(n)
    out['real12'] = (k, {'base64','json'})

    k = []
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name == '_cap13e':
            k.append(n)
        elif isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and (
                n.targets[0].id in ('SW_JS', '_HTML_SHELL') + ALIASES
                or re.match(r'_CAP13_\d+$', n.targets[0].id)):
            k.append(n)
    out['real13'] = (k, set())

    name = re.compile(r"(_GREET|_BRIEF|_HIJ)(\d*|_RE)$")
    k = []
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name in ('_cap14w','_cap34'):
            k.append(n)
        elif isinstance(n, ast.Assign) and len(n.targets) == 1 \
                and isinstance(n.targets[0], ast.Name) \
                and (name.match(n.targets[0].id) or n.targets[0].id in ALIASES + ('_CAP34_BLOB','_CAP34_CACHE')):
            k.append(n)
    out['real14'] = (k, {'re','_lazy_re','base64','json'})

    targets = {"_TIME_CITIES", "_QUALIFIED_SPACE", "_AMBIG_PLACES"}
    k = []
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if n.name in ('_cap15d', '_cap33'):  # real33 blob decoder
                k.append(n)
            continue
        if {x.id for x in ast.walk(n) if isinstance(x, ast.Name)} & targets:
            k.append(n)
        elif isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) \
                and n.targets[0].id in ALIASES + ('_CAP33_BLOB', '_CAP33_CACHE'):
            k.append(n)
    assigned = {x.id for n in k for x in ast.walk(n)
                if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}
    imported = {a.asname or a.name.split('.')[0] for n in k for x in ast.walk(n)
                if isinstance(x, (ast.Import, ast.ImportFrom)) for a in x.names}
    stub = {x.id for n in k for x in ast.walk(n)
            if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load)
            and x.id not in assigned and x.id not in imported
            and x.id not in targets and not hasattr(builtins, x.id)}
    out['real15'] = (k, stub | {'re'})
    return out


class Cap19(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = (ROOT / 'app.py').read_text()
        cls.tree = ast.parse(cls.src)
        cls.keeps = keeps(cls.tree)

    def test_exec_harness_set_and_alias_keeps(self):
        # fix129: exact harness set went stale (constitution
        # resolver spread to ~90 files); the invariant is that
        # every exec harness keeps all alias definitions.
        # Sole exemption: real34 execs only the _cap34 decoder
        # slice, which references no alias.
        found = sorted(p.name for p in (ROOT / 'tests').glob('test_*.py')
                       if re.search(r'\bexec\(compile', p.read_text()))
        self.assertTrue(set(HARNESSES) <= set(found))
        for h in found:
            if h == 'test_capability_real34.py':
                continue
            text = (ROOT / 'tests' / h).read_text()
            for alias in ALIASES:
                self.assertIn(alias, text, f'{h} does not keep {alias}')

    def test_alias_definitions(self):
        defs = {}
        for n in self.tree.body:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 \
                    and isinstance(n.targets[0], ast.Name) \
                    and n.targets[0].id in ALIASES:
                self.assertNotIn(n.targets[0].id, defs)
                defs[n.targets[0].id] = n
        self.assertEqual(sorted(defs), sorted(ALIASES))
        for alias, want in (('_N', None), ('_F', False), ('_T', True)):
            self.assertIs(ast.literal_eval(defs[alias].value), want)
        for alias in ('_CAP16', '_CAP17'):
            self.assertIsInstance(defs[alias].value, ast.Tuple)
            self.assertGreater(len(defs[alias].value.elts), 100)

    def test_no_undefined_exec_time_loads(self):
        for label, (keep, provided) in sorted(self.keeps.items()):
            defined = set(provided)
            for n in keep:
                defined |= stores(n)
            undefined = sorted({nm for n in keep for _, nm in exec_loads(n)
                                if nm not in defined
                                and not hasattr(builtins, nm)})
            self.assertEqual(undefined, [], label)
            # every alias is defined in the slice before its first load
            def_line = {n.targets[0].id: n.lineno for n in keep
                        if isinstance(n, ast.Assign)
                        and isinstance(n.targets[0], ast.Name)
                        and n.targets[0].id in ALIASES}
            self.assertEqual(sorted(def_line), sorted(ALIASES), label)
            for n in keep:
                for line, nm in exec_loads(n):
                    if nm in ALIASES:
                        self.assertLess(def_line[nm], line, (label, nm))


if __name__ == '__main__':
    unittest.main()
