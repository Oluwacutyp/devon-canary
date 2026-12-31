"""capability-real31: lexicon _DELTAS xz storage (Devon Canary).

The 4 _DELTAS entries in lexicon_deck.py held 155,621 chars of
source literals (templates repeated across generations). They
are now one xz/base64 JSON blob (1,296 chars) decoded in place
so _DELTAS keeps its exact (base, head, literal, tail) tuple
shape; app._deck_index decodes the same blob line and indexes
each delta in the old alias shape instead of regex-parsing
delta literals (both duplicated lazy-lexicon blocks).
Aggregate/alternation hashes below were captured on
capability-real30 main c37b8a1d before the change.
"""
import hashlib
import json
import os
import unittest

import app
import lexicon_deck

AGG = "a6dec6fc319571f4f21347ebda50b127348b208315035c37eef7c2e413065fd7"
ALTS = {
    "_D68_ALT_B": (2087246,
                   "6ade24a8afd56cd6f4cf5d0da8c79d23c5460a04c70da461d00d0a9e9cc59972"),
    "_D68_ALT_C": (2087238,
                   "cf9421f0c4b0922c7c3986cada077f82cb0f7d29574c748cd461300efefab713"),
    "_D69_ALT_B": (2705588,
                   "c1c3fb537707bedd638cdfe816043a4d23e06ccc318358bb1b91b88f32eb5fb6"),
    "_D69_ALT_C": (2705581,
                   "90fa7f67962c435688fd93e014541ac46db1780326f52d9e7886a1767e8cbf36"),
}


class DeltasXzStorage(unittest.TestCase):
    def test_deltas_identical(self):
        self.assertEqual(sorted(lexicon_deck._DELTAS), sorted(ALTS))
        for v in lexicon_deck._DELTAS.values():
            self.assertIsInstance(v, tuple)
            self.assertEqual(len(v), 4)
        agg = hashlib.sha256(json.dumps(
            {k: list(v) for k, v in lexicon_deck._DELTAS.items()},
            separators=(",", ":"), sort_keys=True).encode()).hexdigest()
        self.assertEqual(agg, AGG)

    def test_alts_identical_via_deck_and_app_index(self):
        idx = app._deck_index()
        for name, (length, digest) in ALTS.items():
            self.assertIn(name, idx)
            self.assertEqual(idx[name][0], "alias")
            for value in (getattr(lexicon_deck, name),
                          app._deck_blob(name)):
                self.assertEqual(len(value), length)
                self.assertEqual(
                    hashlib.sha256(value.encode()).hexdigest(), digest)

    def test_storage_shrank(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        deck = os.path.getsize(os.path.join(root, "lexicon_deck.py"))
        self.assertLess(deck, 21_300_000)
        with open(os.path.join(root, "lexicon_deck.py"),
                  encoding="utf-8") as f:
            src = f.read()
        self.assertIn("_CAP31_DELTAS_BLOB", src)
        self.assertNotIn('"_D68_ALT_C": ("_D68_ALT_A", 0, \'', src)


if __name__ == "__main__":
    unittest.main()
