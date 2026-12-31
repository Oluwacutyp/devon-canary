"""Capability-real32: MOTION_JS template xz storage (Devon Canary).

The 1,103,488-char MOTION_JS template literal in motion.py is now
one xz/base64 blob decoded in place; the decoded template and the
final __STYLES__-substituted MOTION_JS are byte-identical to
capability-real31 main. AST/text only; motion.py not imported.
Landed != live.
"""
import ast, base64, hashlib, lzma, pathlib, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEMPLATE_SHA = "77db27a22d4a0f025de4cd2fb2f8b42fb59e1df50a45c5bfb6a939d93917bf8a"

class MotionJsXz(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = (ROOT / 'motion.py').read_bytes()
        tree = ast.parse(cls.data)
        blob = None
        for n in tree.body:
            if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == '_CAP32_JS_BLOB':
                blob = n.value.value if isinstance(n.value, ast.Constant) else ''.join(e.value for e in n.value.elts)
        assert blob, '_CAP32_JS_BLOB missing'
        cls.js = lzma.decompress(base64.b64decode(blob)).decode()

    def test_template_parity(self):
        self.assertEqual(len(self.js), 1103488)
        self.assertEqual(hashlib.sha256(self.js.encode()).hexdigest(), TEMPLATE_SHA)
        self.assertIn('__STYLES__', self.js)
        self.assertTrue(self.js.startswith('\n/* motion-v1:'))

    def test_decoder_wired(self):
        src = self.data.decode()
        self.assertEqual(src.count('MOTION_JS = _cap32_js()'), 1)
        self.assertEqual(src.count('MOTION_JS = MOTION_JS.replace("__STYLES__"'), 1)

    def test_size_shrunk(self):
        # real31 main motion.py was 2,142,404 bytes.
        self.assertLess(len(self.data), 1_450_000)

if __name__ == '__main__':
    unittest.main()
