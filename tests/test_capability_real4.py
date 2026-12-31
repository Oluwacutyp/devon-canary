"""Capability-real4: LEGIT generation subsumption invariant (glassfx).

Generations 53..68 must not carry a _Vg_LEGIT entry that also appears in a
later generation (<=69): the later generation's consumers run first in the
wrapper chain with identical legit-branch templates, monotonic caps and
cumulative VOCAB, so the earlier entry is unreachable. This test pins the
invariant plus the proof obligations it rests on. AST only; the packed
mega-file is not imported.
"""
import ast, base64, json, lzma, pathlib, re, collections, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LO, HI = 53, 69
CONSUMERS = {'_label_ok', 'marquee_plan', 'plan_animation', 'split_text_plan'}

def _load():
    data = (ROOT / 'glassfx.py').read_bytes()
    return data, ast.parse(data)

_CAP27 = None
def _cap27_table(tree):
    # capability-real27 respelling: tables live in _CAP27_BLOB
    global _CAP27
    if _CAP27 is None:
        for n in tree.body:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 \
                    and isinstance(n.targets[0], ast.Name) \
                    and n.targets[0].id == '_CAP27_BLOB':
                blob = ast.literal_eval(n.value)
                _CAP27 = json.loads(lzma.decompress(base64.b64decode(blob)))
    return _CAP27

def _lit_list(v, tree=None):
    if isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == '_cap27':
        kind, vals = _cap27_table(tree)[v.args[0].value]
        return list(vals)
    if isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id in ('set', 'frozenset') and v.args:
        v = v.args[0]
    assert isinstance(v, (ast.Set, ast.List, ast.Tuple))
    return [e.value for e in v.elts]

class LegitSubsumption(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.tree = _load()
        cls.assigns = {}
        for n in cls.tree.body:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                cls.assigns.setdefault(n.targets[0].id, []).append(n)
        cls.legit = {g: _lit_list(cls.assigns[f'_V{g}_LEGIT'][0].value, cls.tree) for g in range(LO, HI + 1)}

    def test_no_entry_subsumed_by_later_generation(self):
        later = set()
        for g in range(HI, LO - 1, -1):
            if g < HI:
                overlap = set(self.legit[g]) & later
                self.assertEqual(overlap, set(), f'_V{g}_LEGIT entries subsumed by later generation: {sorted(overlap)[:3]}')
            later |= set(self.legit[g])

    def test_vocab_cumulative_union(self):
        for g in range(LO, HI + 1):
            v = self.assigns[f'_V{g}_VOCAB'][0].value
            self.assertIsInstance(v, ast.BinOp)
            self.assertIsInstance(v.op, ast.BitOr)
            self.assertEqual(v.left.id, f'_V{g-1}_VOCAB')

    def test_consumers_and_chain(self):
        parent = {}
        for n in ast.walk(self.tree):
            for c in ast.iter_child_nodes(n):
                parent[c] = n
        def enc_func(n):
            while n in parent:
                n = parent[n]
                if isinstance(n, ast.FunctionDef):
                    return n
        seen = collections.defaultdict(set)
        for n in ast.walk(self.tree):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and re.fullmatch(r'_V\d+_LEGIT', n.id):
                g = int(re.search(r'\d+', n.id).group())
                if LO <= g <= HI:
                    f = enc_func(n)
                    self.assertIsNotNone(f)
                    seen[g].add(f.name)
        # capability-real7: template-collapsed consumers carry their actual
        # generation reference names in the factory assignment tuple instead
        # of a Name load in the body; count those as the same consumer.
        for n in self.tree.body:
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) \
               and isinstance(n.value.func, ast.Name) and n.value.func.id.startswith('_cap7_make_') \
               and len(n.value.args) == 2 and isinstance(n.value.args[1], ast.Tuple):
                for e in n.value.args[1].elts:
                    if isinstance(e, ast.Constant) and isinstance(e.value, str) \
                       and re.fullmatch(r'_V\d+_LEGIT', e.value):
                        g = int(re.search(r'\d+', e.value).group())
                        if LO <= g <= HI:
                            seen[g].add(n.targets[0].id)
        for g in range(LO, HI + 1):
            self.assertEqual(seen[g], CONSUMERS, g)

    def test_glassfx_shrunk(self):
        # capability-real3 landed at 27,325,845 bytes; real4 must stay far below.
        self.assertLess(len(self.data), 15_000_000)

if __name__ == '__main__':
    unittest.main()
