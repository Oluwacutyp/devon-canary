"""fix121: doors/lexicon miss cost + Peace re-verdict.

Reserved words are pure [a-z]+ (fix120) with lengths 3..161
(literal tail 3..28, D67-D80 ALT_A 3..161; bounds pinned
below), so a shorter/longer label can never be reserved and
must exit before building the literal set or decompressing
14 alt blobs. _member also rescanned ~218MB of alternation
strings (~0.13-0.27s) for every repeat stem check from the
derived-form path; exact results are now bounded-cached in
a cache separate from __contains__ (derived/common-purpose
semantics differ). Peace-xmd clear at 219a4537 is in the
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
class CensusFix121(unittest.TestCase):
    def test_length_miss_fast_no_build(self):
        out = fresh(
            "import time, app\n"
            "t0=time.time(); a='ad' in app._FACET_RESERVED\n"
            "b=('a'*200) in app._FACET_RESERVED\n"
            "print(round(time.time()-t0,3), a, b,"
            " app._FACET_RESERVED._val is None)\n")
        secs, a, b, untouched = out.split()
        self.assertEqual((a, b, untouched), ("False", "False", "True"))
        self.assertLess(float(secs), 1.0)
    def test_member_cache_exact_and_separate(self):
        out = fresh(
            "import time, app\n"
            "r=app._FACET_RESERVED\n"
            "print(r._member('zzzzqqqq'), r._member('tallage'))\n"
            "t0=time.time(); print(r._member('zzzzqqqq'),"
            " round(time.time()-t0,3))\n"
            "print('sauriannesss' in r, r._member('sauriannesss'),"
            " 'gala' in r, 'travel' in r, 'hello' in r)\n")
        lines = out.splitlines()
        self.assertEqual(lines[0], "False True")
        hit, secs = lines[1].split()
        self.assertEqual(hit, "False"); self.assertLess(float(secs), 0.05)
        self.assertEqual(lines[2], "True False False False False")
    def test_reserved_length_bounds(self):
        out = fresh(
            "import app\n"
            "lit=app._FACET_RESERVED._literal()\n"
            "lo=min(map(len,lit)); hi=max(map(len,lit))\n"
            "for d in range(67,81):\n"
            "    parts=getattr(app,f'_D{d}_ALT_A')._real().split('|')\n"
            "    lo=min(lo,min(map(len,parts))); hi=max(hi,max(map(len,parts)))\n"
            "print(lo,hi)\n")
        self.assertEqual(out, "3 161")
if __name__ == "__main__":
    unittest.main()
