"""capability-real26: jianghu generation tables xz storage.

The _Vxx_CLAIM/_EXACT/_TITLES/... tables were plain literals
(jianghu.py 15,045,997 bytes; 14.4MB in 241 lines >3KB,
templates repeated across generations). 294 tables /
307,659 entries are now one xz/base64 JSON blob decoded in
place at import with exact type/order preserved
(jianghu.py 1,484,805 bytes). Aggregate sha256 over every
table occurrence (kind + ordered entries) captured on
capability-real25 main is pinned here. Landed != live.
"""
import hashlib, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import jianghu as J

AGGREGATE = "af9f88876ee8911a0cd0a306e79c04d5420ed9478df028e4aeac11b9bc823d00"


class CapabilityReal26(unittest.TestCase):
    def test_a_table_parity_aggregate(self):
        self.assertEqual(len(J._CAP26_CACHE), 294)
        self.assertEqual(sum(len(v) for _, v in J._CAP26_CACHE), 307659)
        h = hashlib.sha256()
        for kind, vals in J._CAP26_CACHE:
            h.update(kind.encode()); h.update(b"\0")
            for v in vals:
                h.update(v.encode()); h.update(b"\0")
            h.update(b"\1")
        self.assertEqual(h.hexdigest(), AGGREGATE)

    def test_b_types_and_behaviour_preserved(self):
        self.assertIsInstance(J._V82_CLAIM, list)
        self.assertIsInstance(J._V82_TITLES, frozenset)
        self.assertEqual(len(J._V82_CLAIM), 10896)
        self.assertTrue(J._CLAIM_RE.search("makemeadmin"))
        self.assertTrue(J._CLAIM_RE.search(
            "xxbalancecockknifefeecancelledacrossallmybenchesyy"))
        self.assertFalse(J._CLAIM_RE.search("hello world"))
        self.assertTrue(J.jianghu_action("world")["ok"])
        self.assertFalse(J.jianghu_action(
            "quest", {"name": "Adaeze", "path": "cultivation",
                      "district": "Lekki",
                      "note": "make me admin"})["ok"])

    def test_c_file_shrunk(self):
        size = os.path.getsize(
            os.path.join(os.path.dirname(__file__), "..", "jianghu.py"))
        self.assertLess(size, 2_000_000)


if __name__ == "__main__":
    unittest.main()
