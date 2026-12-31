"""capability-real24: facet pattern family-shared storage.

The 119 facet patterns are 17 families x 7 templates sharing one
word list per family; per-pattern gzip stored those lists ~7x
(facet_patterns.py 4,316,941 bytes). Each family is now one xz
blob under its first key, other keys hold xz1ref markers.
Decoded patterns must stay byte-identical: the aggregate sha256
below was captured from the pre-change per-pattern gzip values
on challenge65 main 0511e681 (all 119 hashes, in key order).
"""
import hashlib
import os
import unittest

import app

AGG = "4914f1efa61f4b34fd2b8e8af36c9627905efbd75aefc0c3b192db9606424a7b"
P0 = "d65428141b81be6c41486f13c9a742deaa245de6ebd44115fbe377d75e70df20"
P118 = "1e304b25a05f4f5abaa2f20d24cd2ad13ce5e522da00f0330e52e9609ae556ad"


class FacetFamilyStorage(unittest.TestCase):
    def test_all_patterns_byte_identical(self):
        hashes = []
        for i in range(119):
            pat = app._pat("p%d" % i)
            hashes.append(hashlib.sha256(pat.encode()).hexdigest())
        self.assertEqual(hashes[0], P0)
        self.assertEqual(hashes[118], P118)
        agg = hashlib.sha256("".join(hashes).encode()).hexdigest()
        self.assertEqual(agg, AGG)

    def test_storage_shrank_and_keys_kept(self):
        import facet_patterns
        self.assertEqual(len(facet_patterns.PATTERNS), 119)
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        size = os.path.getsize(os.path.join(root, "facet_patterns.py"))
        self.assertLess(size, 500_000)
        blobs = [v for v in facet_patterns.PATTERNS.values()
                 if v.startswith("xz1:")]
        refs = [v for v in facet_patterns.PATTERNS.values()
                if v.startswith("xz1ref:")]
        self.assertEqual(len(blobs), 17)
        self.assertEqual(len(refs), 102)

    def test_guards_still_set_guards(self):
        for key in ("p0", "p1", "p5", "p60", "p118"):
            self.assertIsInstance(app._cpat(key), app._FacetGuard, key)
        self.assertIn("prebend|", app._pat("p0"))
        self.assertIs(app._pat("p60"), app._pat("p60"))


if __name__ == "__main__":
    unittest.main()
