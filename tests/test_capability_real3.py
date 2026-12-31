"""Capability-real3: duplicate finite-generation entries deleted from
avatar/glassfx with exact parity. Eligible literals are set literals,
list/tuple args to set()/frozenset(), and glassfx _V*_PLURAL_BASES
lists (membership/any/generator use only) -- in every case duplicate
string entries collapse at runtime, so deleting them cannot change
behaviour. This test pins that no duplicates creep back in, without
importing the packed mega-files."""
import ast
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _eligible(node, parent):
    if not isinstance(node, (ast.Set, ast.List, ast.Tuple)):
        return False
    if not node.elts or not all(
            isinstance(e, ast.Constant) and isinstance(e.value, str)
            for e in node.elts):
        return False
    if isinstance(node, ast.Set):
        return True
    p = parent.get(node)
    if (isinstance(p, ast.Call) and isinstance(p.func, ast.Name)
            and p.func.id in ("set", "frozenset") and p.args
            and p.args[0] is node):
        return True
    return (isinstance(node, ast.List) and isinstance(p, ast.Assign)
            and len(p.targets) == 1
            and isinstance(p.targets[0], ast.Name)
            and re.fullmatch(r"_V\d+_PLURAL_BASES",
                             p.targets[0].id) is not None)


def _dup_count(path):
    tree = ast.parse(path.read_bytes())
    parent = {}
    for n in ast.walk(tree):
        for c in ast.iter_child_nodes(n):
            parent[c] = n
    dups = 0
    for node in ast.walk(tree):
        if _eligible(node, parent):
            vals = [e.value for e in node.elts]
            dups += len(vals) - len(set(vals))
    return dups


class CapabilityReal3(unittest.TestCase):
    def test_avatar_no_duplicate_generation_entries(self):
        self.assertEqual(_dup_count(ROOT / "avatar.py"), 0)

    def test_glassfx_no_duplicate_generation_entries(self):
        self.assertEqual(_dup_count(ROOT / "glassfx.py"), 0)

    def test_shape_guard_early_block_still_wired(self):
        for name in ("avatar.py", "glassfx.py"):
            src = (ROOT / name).read_text(errors="ignore")
            self.assertIn("_shape_guard.classify", src)


if __name__ == "__main__":
    unittest.main()
