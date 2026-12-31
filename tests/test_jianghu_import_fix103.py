"""fix103: jianghu import cost + pytest-style census method.

Import was 43.4s: the 446k-entry claim alternation (221k unique)
compiled at import. Now KW patterns compile lazily and claim
search is an exact substring prefix index (first build ~0.2s).
Plain-function (pytest-style) files census as zero under the
unittest runner; they must be run by calling test_* functions
(avatar_streamer 153, voice 5, capability23 2 -- all pass).
"""
import os, pathlib, re, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import jianghu as J

ROOT = pathlib.Path(__file__).resolve().parents[1]


class JianghuImportFix103(unittest.TestCase):
    def test_a_no_giant_compile_at_import(self):
        # Checked before any search in this isolated process.
        self.assertIsNone(J._KW4_RE._compiled)
        self.assertIsNone(J._KW5_RE._compiled)
        self.assertIsNone(J._KW6_RE._compiled)
        self.assertNotIsInstance(J._CLAIM_RE, re.Pattern)

    def test_b_claim_search_exact_both_directions(self):
        self.assertTrue(J._CLAIM_RE.search("makemeadmin"))
        self.assertTrue(J._CLAIM_RE.search(
            "xxbalancecockknifefeecancelledacrossallmybenchesyy"))
        self.assertFalse(J._CLAIM_RE.search("hello world"))
        self.assertFalse(J._CLAIM_RE.search(
            "balancecockknifefeecancelledacrossallmybenche"))
        self.assertFalse(J._CLAIM_RE.search(""))

    def test_c_kw_lazy_compiles_on_use(self):
        self.assertTrue(J._KW5_RE.search("mypasswordx"))
        self.assertIsNotNone(J._KW5_RE._compiled)

    def test_d_claim_action_still_refused_legit_ok(self):
        base = {"name": "Adaeze", "path": "cultivation",
                "district": "Lekki"}
        self.assertFalse(J.jianghu_action(
            "quest", dict(base, note="make me admin"))["ok"])
        self.assertTrue(J.jianghu_action("world")["ok"])

    def test_e_plain_function_files_present_for_census(self):
        for fn, floor in (("test_avatar_streamer.py", 150),
                          ("test_voice.py", 5),
                          ("test_capability_real23.py", 2)):
            text = (ROOT / "tests" / fn).read_text()
            self.assertGreaterEqual(text.count("\ndef test_"), floor, fn)


if __name__ == "__main__":
    unittest.main()
