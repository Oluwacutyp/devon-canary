"""fix120: lexicon first-miss residual + Peace re-verdict.

Reserved words are pure [a-z]+ (literal tail regex, cap29 blob
and D67-D80 ALT_A all verified; charset pinned below), so a
non-[a-z] label can never be reserved. _member used to build
the literal set and decompress all 14 alt blobs (~3.7s) to
answer 'definitely-not-reserved-xyz'. Early exact exit; alpha
membership unchanged. Peace-xmd clear at 1ab4c1e6 is in the
operator report (no devon code).
"""
import os, subprocess, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def fresh(code, timeout=180):
    out = subprocess.run([sys.executable, "-W", "ignore", "-B", "-c", code],
        cwd=ROOT, capture_output=True, text=True, timeout=timeout,
        env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
             "DEVON_MOCK": "1", "HOME": "/tmp",
             "PYTHONDONTWRITEBYTECODE": "1"})
    assert out.returncode == 0, out.stderr[-800:]
    return out.stdout.strip()
class CensusFix120(unittest.TestCase):
    def test_non_az_miss_fast_no_decompress(self):
        out = fresh(
            "import time, app\n"
            "t0=time.time(); m='definitely-not-reserved-xyz' in app._FACET_RESERVED\n"
            "print(round(time.time()-t0,3), m, app._FACET_RESERVED._val is None)\n"
            "print('abc123' in app._FACET_RESERVED, 'Tallage' in app._FACET_RESERVED,"
            " '' in app._FACET_RESERVED, 'two words' in app._FACET_RESERVED)\n")
        lines = out.splitlines(); secs, miss, untouched = lines[0].split()
        self.assertEqual((miss, untouched), ("False", "True"))
        self.assertLess(float(secs), 1.0)
        self.assertEqual(lines[1], "False False False False")
    def test_alpha_membership_exact(self):
        out = fresh(
            "import app\n"
            "print('tallage' in app._FACET_RESERVED, 'prebend' in app._FACET_RESERVED,"
            " 'gala' in app._FACET_RESERVED, 'travel' in app._FACET_RESERVED,"
            " 'zzzzqqqq' in app._FACET_RESERVED, 'hello' in app._FACET_RESERVED)\n")
        self.assertEqual(out, "True True False False False False")
    def test_reserved_charset_pure_az(self):
        out = fresh(
            "import re, app\n"
            "lit=app._FACET_RESERVED._literal()\n"
            "bad=sum(1 for w in lit if not re.fullmatch(r'[a-z]+', w))\n"
            "chars=set()\n"
            "for d in range(67,81): chars |= set(getattr(app, f'_D{d}_ALT_A')._real())\n"
            "print(bad, sorted(chars - set('abcdefghijklmnopqrstuvwxyz|')))\n")
        self.assertEqual(out, "0 []")
if __name__ == "__main__":
    unittest.main()
