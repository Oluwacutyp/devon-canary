"""capability-real27: glassfx generation tables xz storage.

The _Vxx_LEGIT/_REFUSE/_ENC/_VOCAB/... tables were plain
literals (glassfx.py 10,336,395 bytes; 8.2MB in single lines
over 500 chars, templates repeated across generations).
365 tables / 40,929 entries are now one xz/base64 JSON blob
decoded in place at import with exact type preserved (list
order exact; set values exact), glassfx.py 2,269,029 bytes.
Aggregate sha256 over every table occurrence (kind + entries,
sorted for sets) captured on capability-real26 main is pinned
here. Landed != live.
"""
import hashlib, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import glassfx as G

AGGREGATE = "4d1677c7903d85ab6267eabe3fee6844200246e626095ebc7106da0f5f62af1a"


class CapabilityReal27(unittest.TestCase):
    def test_a_table_parity_aggregate(self):
        self.assertEqual(len(G._CAP27_CACHE), 365)
        self.assertEqual(sum(len(v) for _, v in G._CAP27_CACHE), 40929)
        h = hashlib.sha256()
        for kind, vals in G._CAP27_CACHE:
            h.update(kind.encode()); h.update(b"\0")
            for v in (sorted(vals) if kind in "sf" else vals):
                h.update(v.encode()); h.update(b"\0")
            h.update(b"\1")
        self.assertEqual(h.hexdigest(), AGGREGATE)

    def test_b_types_and_behaviour_preserved(self):
        self.assertIsInstance(G._V69_LEGIT, set)
        self.assertEqual(len(G._V69_LEGIT), 1214)
        self.assertIsInstance(G._V69_PLURAL_BASES, list)
        self.assertEqual(len(G._V69_PLURAL_BASES), 1105)
        self.assertEqual(G.VERSION, "glassfx-v82")
        self.assertTrue(G.glassfx_action("health", {})["ok"])
        self.assertFalse(G.glassfx_action("nope", {})["ok"])

    def test_c_file_shrunk(self):
        size = os.path.getsize(
            os.path.join(os.path.dirname(__file__), "..", "glassfx.py"))
        self.assertLess(size, 3_000_000)


if __name__ == "__main__":
    unittest.main()
