"""fix122: doors derived cost / distinct alpha miss.

Distinct derived-label misses each rescanned ~218MB of
D67-D80 alternation strings (~0.2s; doors60 derived ~192s
over 2495 chats). A background-built sorted 32-bit hash
index over the 12.0M ALT_A words answers absence exactly
(hash absent => word absent); hash present falls through
to the exact needle scan, so collisions only cost a scan.
Built once after 8 ALT scans; ordinary chats never pay.
Peace-xmd re-verdict at 963de2ad is in the operator report.
"""
import os, subprocess, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def fresh(code, timeout=240):
    out = subprocess.run([sys.executable, "-W", "ignore", "-B", "-c", code],
        cwd=ROOT, capture_output=True, text=True, timeout=timeout,
        env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
             "DEVON_MOCK": "1", "HOME": "/tmp",
             "PYTHONDONTWRITEBYTECODE": "1"})
    assert out.returncode == 0, out.stderr[-800:]
    return out.stdout.strip()
class CensusFix122(unittest.TestCase):
    def test_index_exact_and_fast(self):
        out = fresh(
            "import time, app\n"
            "r=app._FACET_RESERVED\n"
            "for i in range(8): r._member('zzmiss'+chr(97+i)+'qq')\n"
            "t0=time.time()\n"
            "while getattr(app,'_F122_HASH_IDX',None) is None and time.time()-t0<90: time.sleep(0.2)\n"
            "print('ready', getattr(app,'_F122_HASH_IDX',None) is not None, round(time.time()-t0,1))\n"
            "words=['derived'+chr(97+i)+'nessqq' for i in range(20)]\n"
            "t0=time.time(); res=[r._member(w) for w in words]\n"
            "print('misses', res.count(False), round(time.time()-t0,3))\n"
            "print(r._member('tallage'), r._member('ornithologicses'), r._member('gala'), r._member('hello'), r._member('sauriannesss'), 'sauriannesss' in r)\n")
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("ready True"), out)
        n, secs = lines[1].split()[1:]
        self.assertEqual(n, "20"); self.assertLess(float(secs), 0.5)
        self.assertEqual(lines[2], "True True False False False True")
    def test_no_index_before_threshold(self):
        out = fresh(
            "import app\n"
            "r=app._FACET_RESERVED\n"
            "print(r._member('zzzzqqqq'), getattr(app,'_F122_HASH_IDX',None) is None, getattr(app,'_F122_IDX_STATE',[0])[0])\n")
        self.assertEqual(out, "False True 1")
if __name__ == "__main__":
    unittest.main()
