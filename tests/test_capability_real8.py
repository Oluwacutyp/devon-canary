"""Capability-real8: motion._clean exact-sequence shrink.

_clean carried 147 verbatim copies of one 6-statement labelled-credential
sub block and thousands of consecutive `t = re.sub(CONST, CONST, t, ...)`
statements differing only in the pattern constant. The block is now one
helper (_cap8_label_subs, body verbatim) called at each original position;
consecutive sub-ops sharing (replacement, flags) are one loop over a tuple
of the exact pattern constants, applied in original order. Duplicate
comment-only lines inside _clean were deleted. Expanded op sequence was
verified identical old vs new before landing. AST only; motion.py (2.3MB)
is not imported. Landed != live.
"""
import ast, collections, pathlib, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

class MotionCleanShrink(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = (ROOT / 'motion.py').read_bytes()
        cls.tree = ast.parse(cls.data)
        cls.clean = [n for n in cls.tree.body
                     if isinstance(n, ast.FunctionDef) and n.name == '_clean'][0]
        cls.helper = [n for n in cls.tree.body
                      if isinstance(n, ast.FunctionDef)
                      and n.name == '_cap8_label_subs']

    def test_helper_and_calls(self):
        self.assertEqual(len(self.helper), 1)
        body = self.helper[0].body
        self.assertEqual(len(body), 7)  # 6 subs + return
        self.assertIsInstance(body[-1], ast.Return)
        for stmt in body[:-1]:
            self.assertEqual(stmt.targets[0].id, 't')
            self.assertEqual(stmt.value.func.attr, 'sub')
        calls = [n for n in ast.walk(self.clean) if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Name)
                 and n.func.id == '_cap8_label_subs']
        self.assertEqual(len(calls), 147)

    def test_pattern_loops(self):
        loops = [n for n in self.clean.body if isinstance(n, ast.For)
                 and isinstance(n.target, ast.Name)
                 and n.target.id == '_cap8_pat']
        self.assertEqual(len(loops), 176)
        total = 0
        for loop in loops:
            self.assertIsInstance(loop.iter, ast.Tuple)
            self.assertGreaterEqual(len(loop.iter.elts), 3)
            self.assertTrue(all(isinstance(e, ast.Constant)
                                and isinstance(e.value, str)
                                for e in loop.iter.elts))
            self.assertEqual(len(loop.body), 1)
            total += len(loop.iter.elts)
        self.assertEqual(total, 3070)

    def test_no_duplicate_comment_lines_in_clean(self):
        lines = self.data.decode().splitlines()
        comments = [lines[ln - 1].strip()
                    for ln in range(self.clean.lineno, self.clean.end_lineno + 1)
                    if lines[ln - 1].strip().startswith('#')]
        dup = [c for c, n in collections.Counter(comments).items() if n > 1]
        self.assertEqual(dup, [])

    def test_size_shrunk(self):
        # real7 measured motion.py at 2,533,427 bytes, unchanged.
        self.assertLess(len(self.data), 2_350_000)

if __name__ == '__main__':
    unittest.main()
