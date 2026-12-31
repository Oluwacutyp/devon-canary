"""Capability-real9: MOTION_JS mirror exact-value shrink.

The JS cleaner tables (KEEP<gen>RE / P<gen>, gens 23-189) carried exact
redundancy: 28 P bodies were verbatim copies of the _PC65 entry block
(1 more _PC65 + extras), 27 KEEP regexes were one template
^(?:(?:namework\\s+verb|...)\\s+code\\s+is\\s+.+)$, and thousands of
entry lines ["pat","repl","flags"], repeated the repl/flags suffix.
Now: `..._PC65,`, _cap9k("name:w ...") rebuilding the exact pattern,
and ..._cap9e("repl","flags",["pat",...]) with pattern literal text
preserved byte-for-byte. Decoded table values were verified
byte-identical old vs new in node (340 consts) before landing.
AST/text only; motion.py is not imported. Landed != live.
"""
import ast, pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

def _motion_js(tree):
    # capability-real32: MOTION_JS template is xz-stored; decode blob
    # so assertions below still run on the exact former literal value.
    for n in tree.body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'MOTION_JS' and isinstance(n.value, ast.Constant):
            return n.value.value
    import base64, lzma
    for n in tree.body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == '_CAP32_JS_BLOB':
            blob = n.value.value if isinstance(n.value, ast.Constant) else ''.join(e.value for e in n.value.elts)
            return lzma.decompress(base64.b64decode(blob)).decode()
    raise AssertionError('MOTION_JS not found')

class MotionJsShrink(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = (ROOT / 'motion.py').read_bytes()
        cls.tree = ast.parse(cls.data)
        cls.js = _motion_js(cls.tree)
        cls.lines = cls.js.splitlines()

    def test_helpers_defined_once(self):
        self.assertEqual(self.js.count('const _cap9e='), 1)
        self.assertEqual(self.js.count('const _cap9k='), 1)

    def test_pc_spread_and_keep_template(self):
        self.assertEqual(self.lines.count('..._PC65,'), 29 + 118)  # 29 new + prior gens
        keeps = [l for l in self.lines if re.match(r'const KEEP\d+RE=_cap9k\("', l)]
        self.assertEqual(len(keeps), 27)
        for l in keeps:
            data = l[l.index('"') + 1:l.rindex('"')]
            for pair in data.split(' '):
                name, verb = pair.split(':')
                self.assertRegex(name, r'^[a-z]+$')
                self.assertIn(verb, 'wgh')

    def test_suffix_runs(self):
        headers = [l for l in self.lines if l.startswith('..._cap9e("')]
        self.assertEqual(len(headers), 214)
        for h in headers:
            self.assertRegex(h, r'^\.\.\._cap9e\("[^"]*","[a-z]*",\[$')

    def test_size_shrunk(self):
        # real8 landed motion.py at 2,312,397 bytes; MOTION_JS was 1,244,013.
        self.assertLess(len(self.data), 2_250_000)
        self.assertLess(len(self.js.encode()), 1_180_000)

if __name__ == '__main__':
    unittest.main()
