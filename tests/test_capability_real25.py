"""capability-real25: lexicon deck xz/base64 storage.

The D67-D80 alternation blobs were per-blob gzip/base64
(lexicon_deck.py 35,111,890 + lexicon_deck80.py 13,881,496
bytes). Each blob is now xz/base64 in the same line shape;
app._deck_blob slice-decodes lazily per blob (gzip/base64
shape still decodable as fallback). Decoded alternations must
stay byte-identical: aggregate sha256 below was captured from
the pre-change values on capability-real24 main 3fa87c28
(all 42 _D67-_D80 ALT A/B/C hashes, in order).
"""
import hashlib
import os
import unittest

import app

AGG = "394bfade5239e18611e8c1ed09cbdcd70a4737953ea8386fb311eedd9e27b0f9"
FIRST = "3afc8e86f549"
LAST_LEN = 63828812


class DeckXzStorage(unittest.TestCase):
    def test_all_alts_byte_identical(self):
        hashes = []
        for d in range(67, 81):
            for c in "ABC":
                v = app._deck_blob("_D%d_ALT_%s" % (d, c))
                hashes.append(hashlib.sha256(v.encode()).hexdigest())
                if d == 80 and c == "A":
                    self.assertEqual(len(v), LAST_LEN)
        self.assertTrue(hashes[0].startswith(FIRST))
        agg = hashlib.sha256("".join(hashes).encode()).hexdigest()
        self.assertEqual(agg, AGG)

    def test_storage_shrank(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        deck = os.path.getsize(os.path.join(root, "lexicon_deck.py"))
        deck80 = os.path.getsize(os.path.join(root, "lexicon_deck80.py"))
        self.assertLess(deck, 24_000_000)
        self.assertLess(deck80, 9_000_000)
        self.assertLess(deck + deck80, 33_000_000)

    def test_lazy_and_alias(self):
        self.assertEqual(len(app._deck_blob("_D80_ALT_B")), LAST_LEN)
        self.assertIn("frankalmoign|", app._deck_blob("_D80_ALT_A")[:100])


if __name__ == "__main__":
    unittest.main()
