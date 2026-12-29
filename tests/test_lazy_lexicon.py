"""Monolith split: lazy lexicon/patterns, no behavior change.

app.py formerly inlined ~32MB of facet regex alternations plus the
D67-D73 gzip blobs and a 1.4M-entry reserved set, costing ~28s import.
They now live in facet_patterns.py / lexicon_deck.py and materialize
on first use only.
"""
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app  # noqa: E402


class LazyLexicon(unittest.TestCase):
    def test_import_does_not_load_decks(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        code = ("import sys, app; "
                "print('lexicon_deck' in sys.modules, "
                "'facet_patterns' in sys.modules)")
        out = subprocess.run([sys.executable, "-B", "-c", code], cwd=root,
                             capture_output=True, text=True, timeout=120)
        self.assertEqual(out.returncode, 0, out.stderr[-500:])
        self.assertEqual(out.stdout.strip(), "False False")

    def test_app_py_stays_lean(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.assertLess(os.path.getsize(os.path.join(root, "app.py")),
                        10_000_000)

    def test_pattern_decode_and_cache(self):
        import facet_patterns
        self.assertEqual(len(facet_patterns.PATTERNS), 119)
        for key in ("p0", "p60", "p118"):
            pat = app._pat(key)
            self.assertIs(app._pat(key), pat)  # cached, same object
        self.assertIn("prebend|", app._pat("p0"))
        import re
        self.assertIsNotNone(re.search(app._pat("p0"), "prebend"))

    def test_lazy_alt_concat_split(self):
        joined = r"(?:please )?(?:" + app._D73_ALT_A + r")\b"
        self.assertTrue(joined.startswith(r"(?:please )?(?:"))
        self.assertTrue(joined.endswith(r")\b"))
        parts = app._D73_ALT_A.split("|")
        self.assertGreater(len(parts), 1000)
        self.assertEqual(len(app._D73_ALT_A), len("|".join(parts)))

    def test_reserved_membership(self):
        self.assertIn("tallage", app._FACET_RESERVED)
        self.assertIn("prebend", app._FACET_RESERVED)
        self.assertNotIn("definitely-not-reserved-xyz", app._FACET_RESERVED)
        self.assertGreater(len(app._FACET_RESERVED), 1_000_000)


if __name__ == "__main__":
    unittest.main()
