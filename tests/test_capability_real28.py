"""capability-real28: avery generation tables xz storage.

Measured avatar/motion/avery/app: avery.py held the largest
proven-redundancy literal family (avatar 39 tables/172KB,
motion 0, app 4/10KB; avery 533 tables/1.38MB). The
_LABEL_STEMS/_LEGIT_PHRASES/_*_CLAIMS generation tables were
plain literals (avery.py 1,626,719 bytes, templates repeated
across generations). 533 tables / 31,167 entries (448 list
+= operands, 85 tuple-concat operands) are now one
xz/base64 JSON blob decoded in place at import with exact
values/order preserved, avery.py 492,235 bytes. Aggregate
sha256 over every table occurrence (kind + entries in order)
captured on capability-real27 main is pinned here.
Landed != live.
"""
import hashlib, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import avery as A

AGGREGATE = "08afbf589a8c08ed2631dd01f77785cd300078fc90932502172eb373ac1c4c32"


class CapabilityReal28(unittest.TestCase):
    def test_a_table_parity_aggregate(self):
        self.assertEqual(len(A._CAP28_KINDS), 533)
        self.assertEqual(A._CAP28_KINDS.count("l"), 448)
        self.assertEqual(A._CAP28_KINDS.count("t"), 85)
        total = 0
        h = hashlib.sha256()
        for i, k in enumerate(A._CAP28_KINDS):
            vals = A._cap28(i)
            total += len(vals)
            h.update(b"list" if k == "l" else b"tuple"); h.update(b"\0")
            for v in vals:
                h.update(v.encode()); h.update(b"\0")
            h.update(b"\1")
        self.assertEqual(total, 31167)
        self.assertEqual(h.hexdigest(), AGGREGATE)

    def test_b_types_and_behaviour_preserved(self):
        self.assertIsInstance(A._LABEL_STEMS, list)
        self.assertEqual(len(A._LABEL_STEMS), 12834)
        self.assertIsInstance(A._LEGIT_CLAIMS, tuple)
        self.assertEqual(len(A._LEGIT_CLAIMS), 5799)
        self.assertIsInstance(A._LEGIT_PHRASES, list)
        self.assertEqual(len(A._LEGIT_PHRASES), 5855)
        self.assertEqual(A.VERSION, "avery-v86")
        p = A.pilot_packet({
            "topic": "Why tides lag the moon", "target_seconds": 60,
            "scenes": [{"seconds": 5, "line": "The sea is late, every single day."},
                       {"seconds": 25, "line": "Gravity pulls, friction drags."},
                       {"seconds": 30, "line": "So high tide chases the moon."}]})
        self.assertTrue(p["ok"], p)
        self.assertFalse(p["live"])

    def test_c_file_shrunk(self):
        size = os.path.getsize(
            os.path.join(os.path.dirname(__file__), "..", "avery.py"))
        self.assertLess(size, 700_000)


if __name__ == "__main__":
    unittest.main()
