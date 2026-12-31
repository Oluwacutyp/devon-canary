"""Capability-real10: ENT_RAW lexicon subsumption.

451 of the 2125 HTML5 named entities in MOTION_JS are generated exact
instead of stored: mathematical alphanumeric fr/opf/scr (156, 23
letterlike exceptions), accented Latin via NFC composition (155;
xcirc/odot/sdot/tdot do not compose and stay stored), Greek letters
(48, sequential past the unassigned slot), Cyrillic cy (92, two
sequential blocks). Remaining 1674 stay front-coded, values base36.
Proof before deleting: every generated name/value asserted equal to
the old table; independent node dump of all 2125 ENT entries
byte-identical old vs new. AST/text only; motion.py not imported.
Landed != live.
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

class EntSubsumption(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = (ROOT / 'motion.py').read_bytes()
        tree = ast.parse(cls.data)
        cls.js = _motion_js(tree)
        cls.raw = re.search(r'const ENT_RAW="([^"]*)";', cls.js).group(1)

    def test_generated_families_present(self):
        for frag in ['["fr",0x1d504,0x1d51e]', '["opf",0x1d538,0x1d552]',
                     '["scr",0x1d49c,0x1d4b6]', 'Cfr:0x212d', 'oscr:0x2134',
                     '.normalize("NFC")', '0x391+i+(i>16)',
                     '"IO DJ GJ Juk DS Iuk YI Jser LJ NJ TSH KJ Ubr DZ"',
                     'parseInt(h,36)']:
            self.assertEqual(self.js.count(frag), 1, frag)

    def test_remaining_table(self):
        entries = self.raw.split(';')
        self.assertEqual(len(entries), 1674)
        for e in entries:
            self.assertRegex(e, r'^[0-9a-z][A-Za-z0-9]*:[0-9a-z]+(,[0-9a-z]+)*$')
        # generated names no longer stored; non-composing lookalikes kept
        names = set()
        prev = ''
        for e in entries:
            c = e.index(':'); n = int(e[0], 36)
            name = prev[:n] + e[1:c]; names.add(name); prev = name
        for gone in ['Afr', 'Zopf', 'escr', 'Aacute', 'ccedil', 'Alpha',
                     'omega', 'Acy', 'shchcy', 'IOcy', 'dzcy']:
            self.assertNotIn(gone, names)
        for kept in ['xcirc', 'odot', 'sdot', 'tdot', 'AElig', 'amp']:
            self.assertIn(kept, names)

    def test_size_shrunk(self):
        # real9 landed motion.py at 2,219,509 bytes; ENT_RAW was 22,514.
        self.assertLess(len(self.data), 2_219_509)
        self.assertLess(len(self.raw), 17_000)

if __name__ == '__main__':
    unittest.main()
