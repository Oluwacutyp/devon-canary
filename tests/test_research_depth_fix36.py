import os, re, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app
from test_research_synthesis import SOURCES, GOOD_REPORT

SRC = " ".join(s["text"] for s in SOURCES)

def _report(findings):
    s = GOOD_REPORT.index("## Findings")
    e = GOOD_REPORT.index("## Evidence")
    return GOOD_REPORT[:s] + "## Findings\n" + findings + "\n\n" + GOOD_REPORT[e:]

def _cited(txt):
    return "- " + re.sub(r"\. ", ". [S1] ", txt) + " [S1][S2][S3]"

class ResearchDepthFix36(unittest.TestCase):
    def test_swap_every_fourth_word_paste_rejected(self):
        words = SRC.split()
        for i in range(3, len(words), 4):
            words[i] = "thing"
        ok, reasons = app._research_quality(_report(_cited(" ".join(words))), SOURCES)
        self.assertFalse(ok, reasons)
        self.assertTrue(any("paste" in r or "verbatim" in r or "excerpt" in r
                            for r in reasons), reasons)

    def test_homoglyph_paste_rejected(self):
        h = SRC.lower().translate(str.maketrans(
            {"a": "а", "e": "е", "o": "о", "c": "с", "p": "р",
             "x": "х", "y": "у"}))
        ok, reasons = app._research_quality(_report(_cited(h)), SOURCES)
        self.assertFalse(ok, reasons)
        self.assertTrue(any("paste" in r or "verbatim" in r or "excerpt" in r
                            for r in reasons), reasons)

    def test_good_synthesis_still_passes(self):
        ok, reasons = app._research_quality(GOOD_REPORT, SOURCES)
        self.assertTrue(ok, reasons)

    def test_reserved_membership_without_deck_import(self):
        # Membership must not import lexicon_deck (35MB parse + all
        # blobs + 9.9M-word union set): literal tail + shared ALT sets.
        self.assertTrue("prize" in app._FACET_RESERVED)
        self.assertTrue("frankalmoign" in app._FACET_RESERVED)
        self.assertFalse("zzzqq" in app._FACET_RESERVED)
        self.assertFalse("travel" in app._FACET_RESERVED)
        self.assertFalse("gala" in app._FACET_RESERVED)
        self.assertNotIn("lexicon_deck", sys.modules)

if __name__ == "__main__":
    unittest.main()
