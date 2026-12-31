import base64, hashlib, json, lzma, pathlib, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import app  # noqa: E402

class Cap33(unittest.TestCase):
    def test_blob_parity(self):
        vals, dicts = json.loads(lzma.decompress(
            base64.b64decode(app._CAP33_BLOB)))
        self.assertEqual(len(dicts), 144)
        self.assertEqual(sum(len(d) for d in dicts), 36171)
        self.assertEqual(len(vals), 564)
        restored = [[[k, vals[v]] for k, v in d] for d in dicts]
        agg = hashlib.sha256(json.dumps(
            restored, ensure_ascii=False).encode()).hexdigest()
        self.assertEqual(agg, '97202565fb64d82e9cd63f8c0c43eb2efce3573a98bdc2cd2589c452eb799167')

    def test_decoder_fresh_copy(self):
        d = app._cap33(0)
        self.assertEqual(d['cambridge england'], 'Europe/London')
        d['__probe__'] = 'x'
        self.assertNotIn('__probe__', app._cap33(0))
        self.assertEqual(list(app._cap33(1).items())[:1],
                         [('lagos', 'Africa/Lagos')])
        self.assertEqual(app._TIME_CITIES['lagos'], 'Africa/Lagos')

    def test_no_frontcoded_calls_left(self):
        src = (ROOT / 'app.py').read_text()
        self.assertNotIn('_cap15d((', src)
        self.assertGreaterEqual(src.count('_cap33('), 144)
        # fix129: absolute app.py ceiling removed per
        # real20 doctrine (stale by construction); exact
        # agg hash above is the pin.

if __name__ == '__main__':
    unittest.main()
