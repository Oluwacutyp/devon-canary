"""capability-real30: avatar literal tables xz storage.

avatar.py was 2,849,548 bytes with 1.66MB in 720 single-line
literal tables (496 list / 216 set / 5 tuple / 3 str, 101,081
entries, templates repeated across generations). They are now
one xz/base64 JSON blob decoded lazily on first use;
_cap30(i) returns a fresh copy for list/set/dict so mutation
semantics match a literal exactly. avatar.py is 1,425,742
bytes. Aggregate sha256 over every table occurrence (kind +
canonical JSON) captured on capability-real29 main
(9309301c) is pinned here.

_V29_KNOWN is derived from module source words, so the blob
would have changed it (24,231 literal words gone, 20,893
base64-fragment words added). _cap30_known_fix preserves it
exactly: subtract blob-chunk fragment words, add words from
the decoded literal values, plus a measured residual
correction. _V29_KNOWN/_V96_KNOWN hashes pinned below match
capability-real29 main exactly. Landed != live.
"""
import hashlib, json, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import avatar as A

AGGREGATE = "c45f5826f8766f9c347f90a8bdb5bc148b25c369d4e1db10fc14bedba6154db0"
KNOWN29 = "dc6e518b5e86210f93b76178f60e5c2af6d7631bbd7be73a64023ed1b26ef917"
KNOWN96 = "c0f866c479522494b293208e37ef44be5e63384b726a3856d74c674f92e077a3"


class CapabilityReal30(unittest.TestCase):
    def test_a_table_parity_aggregate(self):
        A._cap30(0)
        cache = A._CAP30_CACHE
        self.assertEqual(len(cache), 720)
        kinds = [k for k, v in cache]
        self.assertEqual(kinds.count("list"), 496)
        self.assertEqual(kinds.count("set"), 216)
        self.assertEqual(kinds.count("tuple"), 5)
        self.assertEqual(kinds.count("str"), 3)
        total = 0
        h = hashlib.sha256()
        for kind, val in cache:
            total += 1 if kind == "str" else len(val)
            h.update(kind.encode()); h.update(b"\0")
            h.update(json.dumps(val, ensure_ascii=False, sort_keys=True,
                                 separators=(",", ":")).encode())
            h.update(b"\0")
        self.assertEqual(total, 101081)
        self.assertEqual(h.hexdigest(), AGGREGATE)

    def test_b_fresh_copy_mutation_semantics(self):
        A._cap30(0)
        li = next(i for i, (k, v) in enumerate(A._CAP30_CACHE) if k == "list")
        si = next(i for i, (k, v) in enumerate(A._CAP30_CACHE) if k == "set")
        a = A._cap30(li); a.append("cap30-probe")
        self.assertNotIn("cap30-probe", A._cap30(li))
        s = A._cap30(si); s.add("cap30-probe")
        self.assertNotIn("cap30-probe", A._cap30(si))
        self.assertIsInstance(A._cap30(si), set)
        ti = next(i for i, (k, v) in enumerate(A._CAP30_CACHE) if k == "tuple")
        self.assertIsInstance(A._cap30(ti), tuple)

    def test_c_source_derived_known_sets_preserved(self):
        for name, pin, size in (("_V29_KNOWN", KNOWN29, 33528),
                                ("_V96_KNOWN", KNOWN96, 33529)):
            words = sorted(getattr(A, name))
            self.assertEqual(len(words), size, name)
            digest = hashlib.sha256(json.dumps(words).encode()).hexdigest()
            self.assertEqual(digest, pin, name)


if __name__ == "__main__":
    unittest.main()
