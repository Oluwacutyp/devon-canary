"""fix111 seed: glassfx overlay b85 + deck reserved lazy.

Original: import glassfx ~2.26s (overlay unpack uses pure-python
base64.b85decode, 63 calls / ~2.4MB) and import lexicon_deck
~6.8s (builds the ~11.9M-word _FACET_RESERVED set at import even
for alt-only users). Fast exact b85decode shimmed during glassfx
module exec only (restored after, like re.compile); deck reserved
set builds lazily on first attribute access via module __getattr__
(identical set, cached). Avatar/jianghu/app parse-bound, named.
"""
import base64
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import glassfx  # noqa: E402
import lexicon_deck  # noqa: E402


def _fresh_import_secs(mod):
    code = ("import time,sys,os;"
            "sys.path.insert(0,'src' if os.path.isdir('src') else '.');"
            "t0=time.time();__import__(%r);"
            "print(round(time.time()-t0,2))" % mod)
    root = os.path.join(os.path.dirname(__file__), "..", "..")
    p = subprocess.run([sys.executable, "-c", code], cwd=root,
                       capture_output=True, text=True, timeout=120,
                       env={**os.environ, "DEVON_MOCK": "1"})
    assert p.returncode == 0, p.stderr[-500:]
    return float(p.stdout.strip().splitlines()[-1])


class ImportsDeckFix111(unittest.TestCase):
    def test_glassfx_fresh_import_fast(self):
        self.assertLess(min(_fresh_import_secs("glassfx"),
                                _fresh_import_secs("glassfx")), 2.15)

    def test_deck_fresh_import_fast(self):
        self.assertLess(_fresh_import_secs("lexicon_deck"), 3.5)

    def test_fast_b85_equivalence(self):
        fast = glassfx._f111_fast_b85decode
        for raw in (b"", b"a", b"ab", b"abc", b"abcd", b"abcde",
                    bytes(range(256)) * 40, os.urandom(100003)):
            enc = base64.b85encode(raw)
            self.assertEqual(fast(enc), raw)
            self.assertEqual(fast(enc.decode("ascii")), raw)
            self.assertEqual(fast(bytearray(enc)), raw)
        self.assertEqual(fast(b"a"), base64.b85decode(b"a"))
        self.assertEqual(fast(b"0"), base64.b85decode(b"0"))
        for bad in (b"ab\x00de", b"~~~~~", "ééééé"):
            with self.assertRaises(ValueError):
                fast(bad)
            with self.assertRaises(ValueError):
                base64.b85decode(bad)

    def test_b85_restored_after_import(self):
        self.assertIsNot(base64.b85decode,
                         getattr(glassfx, "_f111_fast_b85decode", None))
        self.assertEqual(base64.b85decode(base64.b85encode(b"xy")), b"xy")

    def test_deck_reserved_identical_and_cached(self):
        reserved = lexicon_deck._FACET_RESERVED
        self.assertIs(reserved, lexicon_deck._FACET_RESERVED)
        self.assertGreater(len(reserved), 9000000)
        for word in ("prize", "voucher", "hermeneutics"):
            self.assertIn(word, reserved)
        self.assertNotIn("zzzqqq-not-a-word", reserved)
        # alt strings still present at import, unchanged shape
        self.assertIn("|", lexicon_deck._D80_ALT_A[:200])

    def test_glassfx_equivalence(self):
        self.assertEqual(glassfx.VERSION, "glassfx-v82")
        ok, _ = glassfx._label_ok("hello world")
        self.assertTrue(ok)


if __name__ == "__main__":
    unittest.main()
