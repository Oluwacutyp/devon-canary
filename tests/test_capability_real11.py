"""Capability-real11: prose/mods/studio lexicon subsumption.

Python _ABSTRACT/_PROSE/_MODS/_STATUS/_DERIVED/_STEMS and the 16 JS
word tables in MOTION_JS (_PROSE65/_MODS65/_ABSTRACT65/stems/derived/
nouns/tailSet/_absSet/_modSet/KEEP20/22/21/np/noun/abstract/_mods)
stored sorted-word prefixes repeatedly, plus 1,539 duplicate entries
inside JS Set() constructions. Now front-coded exact (base36 prefix
length + suffix); _PROSE stores only its residual over _ABSTRACT and
_STEMS only its residual over _PROSE (subset relations asserted
before deleting). Proof: decoded sets identical old vs new for all
6 Python sets and all 16 JS tables (node dump, 14,504 entries);
remainder outside tables identical; import battery byte-identical.
motion.py 2,215,405 -> 2,134,525 bytes (-80,880). AST/text only;
motion.py not imported. Landed != live.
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

def decode(s):
    out, prev = set(), ''
    for tok in s.split(' '):
        w = prev[:int(tok[0], 36)] + tok[1:]
        out.add(w); prev = w
    return out

class ProseModsSubsumption(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = (ROOT / 'motion.py').read_bytes()
        cls.src = cls.data.decode()
        tree = ast.parse(cls.src)
        cls.js = _motion_js(tree)

    def test_python_tables_exact_counts(self):
        # residual counts; unions restore full sets (abstract<=prose<=stems)
        want = {'_ABSTRACT': 569, '_PROSE': 1345, '_MODS': 1075,
                '_STATUS': 208, '_DERIVED': 3582, '_STEMS': 983}
        got = {}
        for m in re.finditer(r'^(_[A-Z]+) = _cap11w\("([a-z0-9 -]+)"\)( \| _[A-Z]+)?$',
                             self.src, re.M):
            got[m.group(1)] = decode(m.group(2))
        self.assertEqual({k: len(v) for k, v in got.items()}, want)
        prose = got['_PROSE'] | got['_ABSTRACT']
        stems = got['_STEMS'] | prose
        self.assertEqual(len(prose), 1914)
        self.assertEqual(len(stems), 2897)
        for w in ['attentiongrabbing', 'well-known', 'love']:
            self.assertIn(w, prose)
        for w in ['conceivably', 'notable']:
            self.assertTrue(w in got['_MODS'] or w in got['_DERIVED'])

    def test_js_tables_exact_counts(self):
        want = {'_PROSE65': 1904, '_MODS65': 1742, '_ABSTRACT65': 613,
                'stems': 1279, 'derived': 3317, 'nouns': 180,
                'tailSet': 796, '_absSet': 176, '_modSet': 748,
                'KEEP20': 166, 'KEEP22': 1033, 'KEEP21': 1106,
                'np': 54, 'noun': 43, 'abstract': 599, '_mods': 748}
        got = {}
        for m in re.finditer(r'const ([A-Za-z_$][\w$]*)=_cap11w\("([a-z0-9 -]+)"\);', self.js):
            got[m.group(1)] = decode(m.group(2))
        self.assertEqual({k: len(v) for k, v in got.items()}, want)
        self.assertEqual(got['_modSet'], got['_mods'])
        self.assertTrue(got['_ABSTRACT65'] <= got['_PROSE65'])
        self.assertEqual(self.js.count('const _cap11w='), 1)

    def test_size_shrunk(self):
        self.assertLess(len(self.data), 2_215_405 - 80_000)

if __name__ == '__main__':
    unittest.main()
