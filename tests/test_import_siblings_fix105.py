"""fix105 seed: import siblings must not burn tens of seconds.

Original: import avery ~71s (85 eager re.compile incl. chained
.pattern rebuilds + ~73 full _enc_variants recomputes as the stem
set grew), import glassfx ~2.3s (127 eager compiles), import
motion ~0.1s (already fast; first _clean ~2s compile latency is
a named residual). Lazy proxies + incremental _enc_variants;
semantics identical.
"""
import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import avery  # noqa: E402
import glassfx  # noqa: E402
import motion  # noqa: E402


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


class ImportSiblingsFix105(unittest.TestCase):
    def test_avery_fresh_import_fast(self):
        self.assertLess(_fresh_import_secs("avery"), 20.0)

    def test_glassfx_fresh_import_fast(self):
        self.assertLess(_fresh_import_secs("glassfx"), 2.2)

    def test_motion_import_fast(self):
        self.assertLess(_fresh_import_secs("motion"), 1.0)
        self.assertEqual(motion.ease("linear", 0.5), 0.5)

    def test_encoded_stems_identical(self):
        out = set()
        for st in avery._STEM_SET:
            if not st.isalpha():
                continue
            for shift in range(1, 26):
                out.add("".join(
                    chr((ord(c) - 97 + shift) % 26 + 97) for c in st))
            out.add(st.translate(str.maketrans(
                "abcdefghijklmnopqrstuvwxyz",
                "zyxwvutsrqponmlkjihgfedcba")))
        self.assertEqual(out - avery._STEM_SET, avery._ENCODED_STEMS)

    def test_lazy_equivalence(self):
        samples = ["hello world", "password hunter2", "x" * 60]
        for mod, names in (
                (avery, ("_SECRET_VALUE", "_SECRET_VALUE5",
                         "_LONG_STEM_RE")),
                (glassfx, ("_SECRET_LABEL", "_LEGIT_TAIL", "_JWT"))):
            for name in names:
                lazy = getattr(mod, name)
                for s in samples:
                    got = lazy.search(s)
                    ref = re.compile(lazy.pattern, lazy.flags).search(s)
                    self.assertEqual(bool(got), bool(ref), (name, s[:20]))
                    if got and ref:
                        self.assertEqual(got.group(0), ref.group(0), name)

    def test_re_compile_restored(self):
        pat = re.compile("a+")
        self.assertIsInstance(pat, re.Pattern)
        self.assertEqual(pat.search("caaab").group(0), "aaa")


if __name__ == "__main__":
    unittest.main()
