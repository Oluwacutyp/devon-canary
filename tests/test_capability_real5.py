"""Capability-real5: exact-value subsumption invariant (avatar + glassfx).

Only proven entries were deleted: every touched name keeps its exact value.
- glassfx MNEM 54..69 / ACTIONS+KINDS 42..69 are copies/unions of the
  previous generation plus only the new words (prev was a subset).
- glassfx PLURAL_BASES seq-prefix generations are prev list + suffix.
- Union/AugAssign literal operands carry no entry already covered by the
  other operands (sequentially), in glassfx VOCAB and avatar families.
AST only; the packed mega-files are not imported.
"""
import ast, base64, json, lzma, pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

def _lit(v):
    if isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id in ('set','frozenset','tuple','list') and len(v.args)==1:
        a = v.args[0]
        if isinstance(a, ast.Constant) and isinstance(a.value, str): return a.value.split()
        if isinstance(a, ast.Call) and isinstance(a.func, ast.Attribute) and a.func.attr=='split' and isinstance(a.func.value, ast.Constant):
            return a.func.value.value.split()
        v = a
    if isinstance(v, (ast.Set, ast.List, ast.Tuple)) and all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in v.elts):
        return [e.value for e in v.elts]
    return None

def _assigns(tree):
    out = {}
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0], ast.Name):
            out.setdefault(n.targets[0].id, []).append(n)
    return out

def _cap27_table(tree):
    # capability-real27 respelling: tables live in _CAP27_BLOB
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 \
                and isinstance(n.targets[0], ast.Name) \
                and n.targets[0].id == '_CAP27_BLOB':
            blob = ast.literal_eval(n.value)
            return json.loads(lzma.decompress(base64.b64decode(blob)))
    return []

def _static_env(tree):
    env = {}
    cap27 = _cap27_table(tree)
    def ev(v):
        if isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == '_cap27' and cap27:
            return set(cap27[v.args[0].value][1])
        ll = _lit(v)
        if ll is not None: return set(ll)
        if isinstance(v, ast.Name): return env.get(v.id)
        if isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id in ('set','frozenset','list','tuple') and len(v.args)==1:
            return ev(v.args[0])
        if isinstance(v, ast.BinOp) and isinstance(v.op, (ast.BitOr, ast.Add)):
            l, r = ev(v.left), ev(v.right)
            return (l|r) if l is not None and r is not None else None
        if isinstance(v, ast.BinOp) and isinstance(v.op, ast.Sub):
            l, r = ev(v.left), ev(v.right)
            return (l-r) if l is not None and r is not None else None
        return None
    return env, ev

class ExactValueSubsumption(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = {}
        for fn in ('glassfx.py', 'avatar.py'):
            data = (ROOT/fn).read_bytes()
            cls.files[fn] = (data, ast.parse(data))

    def test_mnem_actions_kinds_chain(self):
        _, tree = self.files['glassfx.py']; assigns = _assigns(tree)
        for fam, lo in (('MNEM', 54), ('ACTIONS', 42), ('KINDS', 42)):
            for g in range(lo, 70):
                src = ast.unparse(assigns[f'_V{g}_{fam}'][0].value)
                self.assertTrue(src.startswith(f'set(_V{g-1}_{fam})') or src.startswith(f'_V{g-1}_{fam} | set(') or src.startswith(f'_V{g-1}_{fam} | _cap27('), (fam, g, src[:80]))

    def test_plural_seq_prefix_chain(self):
        _, tree = self.files['glassfx.py']; assigns = _assigns(tree)
        chained = 0
        for g in range(34, 70):
            src = ast.unparse(assigns[f'_V{g}_PLURAL_BASES'][0].value)
            if src.startswith(f'_V{g-1}_PLURAL_BASES + [') or src.startswith(f'_V{g-1}_PLURAL_BASES + _cap27('):
                chained += 1
        self.assertGreaterEqual(chained, 10)

    def test_no_redundant_union_literal_entries(self):
        for fn, (_, tree) in self.files.items():
            env, ev = _static_env(tree)
            def operands(v):
                if isinstance(v, ast.BinOp) and isinstance(v.op, ast.BitOr):
                    return operands(v.left) + operands(v.right)
                return [v]
            def is_literal(v):
                return (isinstance(v, ast.Set) and _lit(v) is not None) or (
                    isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id=='set'
                    and len(v.args)==1 and isinstance(v.args[0], (ast.List, ast.Set)) and _lit(v) is not None)
            for n in tree.body:
                if isinstance(n, ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0], ast.Name):
                    ops = operands(n.value)
                    if len(ops) > 1:
                        vals = [ev(o) for o in ops]
                        if all(x is not None for x in vals):
                            accumulated = set()
                            for i, op in enumerate(ops):
                                later = set()
                                for x in vals[i+1:]: later |= x
                                if is_literal(op):
                                    redundant = [x for x in _lit(op) if x in (accumulated|later)]
                                    self.assertEqual(redundant, [], (fn, n.targets[0].id, redundant[:3]))
                                    accumulated |= {x for x in _lit(op) if x not in (accumulated|later)}
                                else:
                                    accumulated |= vals[i]
                    s = ev(n.value)
                    if s is not None: env[n.targets[0].id] = set(s)
                    else: env.pop(n.targets[0].id, None)
                elif isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name) and isinstance(n.op, ast.BitOr):
                    if n.target.id in env and is_literal(n.value):
                        redundant = [x for x in _lit(n.value) if x in env[n.target.id]]
                        self.assertEqual(redundant, [], (fn, n.target.id, redundant[:3]))
                    s = ev(n.value)
                    if s is not None and n.target.id in env: env[n.target.id] |= s
                    else: env.pop(n.target.id, None)
                elif isinstance(n, (ast.For, ast.While, ast.Try)):
                    for sub in ast.walk(n):
                        if isinstance(sub, ast.Name) and isinstance(sub.ctx, (ast.Store, ast.Del)):
                            env.pop(sub.id, None)

    def test_sizes_shrunk(self):
        # real4 landed glassfx at 11,230,787; avatar was 3,897,173.
        self.assertLess(len(self.files['glassfx.py'][0]), 10_900_000)
        self.assertLess(len(self.files['avatar.py'][0]), 3_895_000)

if __name__ == '__main__':
    unittest.main()
