"""Capability-real6: avatar function-generation template subsumption.

1,182 generation defs across 26 template groups (AST-identical modulo
generation identifiers, constants exact) were replaced by one factory per
group plus a one-line assignment per generation carrying its actual
reference names. Gen references are bound at call entry via
globals()[name], deferring lookup exactly like the original global
reference (rebinding loops and prev-capture order preserved).
AST only; the packed mega-file is not imported.
"""
import ast, collections, copy, hashlib, pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
GEN = re.compile(r'^(_[vVfF])(\d+)(.*)$')

def _normname(s):
    m = GEN.match(s)
    return m.group(1) + 'G' + m.group(3) if m else s

class _Norm(ast.NodeTransformer):
    def visit_Name(self, n): n.id = _normname(n.id); return n
    def visit_FunctionDef(self, n):
        self.generic_visit(n); n.name = _normname(n.name); return n
    def visit_arg(self, n): return n

class TemplateSubsumption(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = (ROOT / 'avatar.py').read_bytes()
        cls.tree = ast.parse(cls.data)
        cls.factories = [n for n in cls.tree.body
                         if isinstance(n, ast.FunctionDef) and n.name.startswith('_cap6_make_')]
        cls.factory_names = {n.name for n in cls.factories}
        cls.assigns = [n for n in cls.tree.body
                       if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call)
                       and isinstance(n.value.func, ast.Name)
                       and n.value.func.id in cls.factory_names]

    def test_factories_and_assignments(self):
        self.assertEqual(len(self.factories), 26)
        self.assertEqual(len(self.assigns), 1182)
        cnt = collections.Counter(n.value.func.id for n in self.assigns)
        self.assertTrue(all(v >= 3 for v in cnt.values()))
        for n in self.assigns:
            # assignment target name matches the __name__ handed to the factory
            self.assertEqual(n.targets[0].id, n.value.args[0].value)
            refs = [e.value for e in n.value.args[1].elts]
            self.assertTrue(all(GEN.match(r) for r in refs))

    def test_factory_shape(self):
        for f in self.factories:
            inner = f.body[0]
            self.assertIsInstance(inner, ast.FunctionDef)
            self.assertEqual(inner.decorator_list, [])
            # entry lookups bind _cap6_* locals from globals()[_cap6_refs[j]]
            lookups = 0
            for stmt in inner.body:
                if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 \
                        and isinstance(stmt.targets[0], ast.Name) \
                        and stmt.targets[0].id.startswith('_cap6_') \
                        and 'globals()' in ast.unparse(stmt.value):
                    lookups += 1
                else:
                    break
            self.assertGreaterEqual(lookups, 1, f.name)

    def test_no_large_duplicate_template_groups_remain(self):
        groups = collections.defaultdict(list)
        for n in self.tree.body:
            if isinstance(n, ast.FunctionDef) and not n.name.startswith('_cap6_make_'):
                m = _Norm().visit(copy.deepcopy(n)); m.name = 'F'
                groups[hashlib.sha256(ast.dump(m).encode()).hexdigest()].append(n)
        # Remaining duplicates are the honestly-skipped families (one-liner
        # squash/norm, decorated norm_cached, encoded alignment, legit
        # net-negative, 7-member variants): each group < 70 members and
        # total duplicate-member bytes well under the 1,045,422 deleted.
        dup_members = sum(len(v) for v in groups.values() if len(v) >= 3)
        self.assertLess(dup_members, 400)

    def test_size_shrunk(self):
        # real5 landed avatar.py at 3,893,683 bytes.
        self.assertLess(len(self.data), 2_900_000)

if __name__ == '__main__':
    unittest.main()
