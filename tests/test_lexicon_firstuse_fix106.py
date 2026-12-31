"""fix106: lexicon first-use + avery import residual.

First unknown label word used to build all 14 D67-D80 alt
frozensets (11.9M words, ~6.1s) inside _LazyReserved._member.
Now exact boundary-substring scan of the alternation strings
(set already built by a guard is still used). Avery residual:
translate tables for encoded stems + squash/norm cache caps
that thrashed at import. Motion first _clean (~2s pattern
compiles) and direct lexicon_deck import (~6.4s) are named
residuals, correctness-pinned only.
"""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fresh(code, timeout=180):
    out = subprocess.run(
        [sys.executable, "-W", "ignore", "-B", "-c", code], cwd=ROOT,
        capture_output=True, text=True, timeout=timeout,
        env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
             "DEVON_MOCK": "1", "HOME": "/tmp",
             "PYTHONDONTWRITEBYTECODE": "1"})
    assert out.returncode == 0, out.stderr[-800:]
    return out.stdout.strip()


class LexiconFirstUseFix106(unittest.TestCase):
    def test_reserved_first_miss_fast_and_exact(self):
        out = fresh(
            "import time, app\n"
            "t0=time.time(); miss='definitely-not-reserved-xyz' in app._FACET_RESERVED\n"
            "print(round(time.time()-t0,3), miss)\n"
            "print('tallage' in app._FACET_RESERVED,"
            " 'prebend' in app._FACET_RESERVED,"
            " 'gala' in app._FACET_RESERVED,"
            " 'travel' in app._FACET_RESERVED)\n")
        lines = out.splitlines()
        secs, miss = lines[0].split()
        self.assertEqual(miss, "False")
        self.assertLess(float(secs), 3.0)  # was ~6.1s set build
        self.assertEqual(lines[1], "True True False False")

    def test_member_matches_alt_sets(self):
        out = fresh(
            "import app\n"
            "samples=['tallage','prebend','gala','zzzzqqqq',"
            "'entomologics','malacologics','prize','saurianness','entomologica','malacologica']\n"
            "news=[app._FACET_RESERVED._member(w) for w in samples]\n"
            "for w,new in zip(samples,news):\n"
            "    old=any(w in app._alt_set(getattr(app,"
            "f'_D{d}_ALT_A')) for d in range(67,81))\n"
            "    print(w, new, old, new==old or w in"
            " app._FACET_RESERVED._literal())\n")
        for line in out.splitlines():
            self.assertTrue(line.endswith("True"), line)

    def test_avery_import_fast_encoded_identical_count(self):
        out = fresh(
            "import time; t0=time.time(); import avery\n"
            "print(round(time.time()-t0,3), len(avery._ENCODED_STEMS))\n")
        secs, count = out.split()
        self.assertEqual(count, "318048")
        self.assertLess(float(secs), 5.0)  # was ~6.3s

    def test_motion_first_clean_correct_named_residual(self):
        out = fresh(
            "import motion\n"
            "print(repr(motion._clean('hello world this is a test')))\n"
            "print(repr(motion._clean('hello world this is a test')))\n")
        lines = out.splitlines()
        self.assertEqual(lines[0], lines[1])
        self.assertIn("hello", lines[0])


if __name__ == "__main__":
    unittest.main()
