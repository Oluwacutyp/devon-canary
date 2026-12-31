"""capability-real29: lexicon reserved-tail xz storage.

Measured lexicon reserved tail / avatar / docs on
capability-real28 main 32056ddb: reserved tail was 2,571,007
bytes of source literals (131,667 entries, 130,814 unique);
avatar top-level literal tables 68 / 318,474 bytes; docs/
index.html 1,902,036 bytes static mirror. The reserved tail
was the largest proven redundancy: it is now one xz/base64
JSON blob in lexicon_deck.py, decoded lazily when the
reserved set is built, and app._LazyReserved decodes the
same blob through its deck index (it formerly regex-parsed
the tail literals). Hashes below were captured from the
pre-change values on capability-real28 main.
"""
import hashlib
import json
import os
import unittest

import app
import lexicon_deck

TAIL_AGG = "5b255384ad8829ad35814f3991186bc95aae7ee3ec427f432ce73ba6bb493b7b"
LITERAL_AGG = "1882f2b3bb339466b872027e495295b287b72fe6fff08e49289cba558cdb80dc"


class ReservedTailXz(unittest.TestCase):
    def test_tail_entries_identical(self):
        vals = lexicon_deck._cap29_reserved_tail()
        self.assertEqual(len(vals), 131667)
        self.assertEqual(len(set(vals)), 130814)
        agg = hashlib.sha256(json.dumps(vals).encode()).hexdigest()
        self.assertEqual(agg, TAIL_AGG)

    def test_app_literal_set_identical(self):
        lit = app._FACET_RESERVED._literal()
        self.assertEqual(len(lit), 132826)
        agg = hashlib.sha256(
            "\n".join(sorted(lit)).encode()).hexdigest()
        self.assertEqual(agg, LITERAL_AGG)
        # tail-only and head words both present, no deck import
        self.assertIn("ununtalusy", lit)
        self.assertIn("tallage", lit)
        self.assertNotIn("definitely-not-reserved-xyz", lit)

    def test_storage_shrank(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        deck = os.path.getsize(os.path.join(root, "lexicon_deck.py"))
        self.assertLess(deck, 22_000_000)


if __name__ == "__main__":
    unittest.main()
