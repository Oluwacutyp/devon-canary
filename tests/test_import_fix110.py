"""fix110 seed: avery import residual + glassfx named residual.

Original: import avery ~3.7s. Layers rebuild _LONG_STEM_RE ~73
times re-escaping the same stems (537k re.escape calls), expand
encoded stems with 26 small translates per stem, and copy the
318k encoded set on every _enc_variants() call. Cached re.escape
during module exec + joined-blob translate + live encoded set;
values identical. Glassfx import ~2.3s is a named residual
(overlay compile/json/decompress, no duplicate unpack); only
equivalence is pinned here, no new timing bound.
"""
import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import avery  # noqa: E402
import glassfx  # noqa: E402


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


class ImportFix110(unittest.TestCase):
    def test_avery_fresh_import_fast(self):
        self.assertLess(_fresh_import_secs("avery"), 2.2)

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
        self.assertEqual(len(avery._ENCODED_STEMS), 318048)

    def test_long_stem_pattern_identical(self):
        expect = "|".join(sorted(
            (re.escape(x) for x in avery._STEMS_SQ if len(x) >= 5),
            key=len, reverse=True))
        self.assertEqual(avery._LONG_STEM_RE.pattern, expect)

    def test_re_escape_restored(self):
        self.assertEqual(re.escape("a.b+c"), r"a\.b\+c")
        self.assertIsNot(re.escape, getattr(avery, "_f110_cached_escape", None))

    def test_glassfx_equivalence_named_residual(self):
        self.assertEqual(glassfx.VERSION, "glassfx-v82")
        ok, _ = glassfx._label_ok("hello world")
        self.assertTrue(ok)


if __name__ == "__main__":
    unittest.main()
