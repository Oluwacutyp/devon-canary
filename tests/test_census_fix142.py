import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix142.json"))
sys.path.insert(0, str(ROOT))
import app  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
import conftest  # noqa: E402
import test_pytest_style_fix26 as agg  # noqa: E402

SURF = {"brain": "demo.brain", "operator": "demo.operator",
        "submission": "demo.submission", "entry": "demo.entry",
        "evidence": "demo.evidence", "rehearsal": "demo.rehearsal",
        "demo": "demo.script", "automation": "automation.status"}

class Fix142(unittest.TestCase):
    def test_exact_panel_board_doors(self):
        for suf in ("panel", "board"):
            for s, tool in SURF.items():
                q = f"{s} {suf}"
                r = app.chat(q, session="fix142a")
                self.assertEqual(r["tool"], tool, q)
                self.assertTrue(
                    "live=false" in r["reply"] or
                    "live=False" in r["reply"] or
                    "recorded_signed_receipt=False" in r["reply"], q)
    def test_exact_card_dashboard_doors(self):
        for suf in ("card", "dashboard"):
            for s, tool in SURF.items():
                q = f"{s} {suf}"
                r = app.chat(q, session="fix142b")
                self.assertEqual(r["tool"], tool, q)
    def test_brain_panel_groq_never_fallback(self):
        r = app.chat("brain panel", session="fix142c")
        self.assertIn("Groq primary", r["reply"])
        self.assertIn("never by fallback", r["reply"])
    def test_suffixed_not_hijacked(self):
        for q, tool in (("brain panel please", "demo.brain"),
                        ("operator board of my rent task",
                         "demo.operator"),
                        ("demo dashboard of my rent task",
                         "demo.script")):
            self.assertNotEqual(
                app.chat(q, session="fix142d")["tool"], tool, q)
    def test_zero30_aggregator_guard(self):
        self.assertEqual(len(agg.MODULES), 30)
        suite = agg.load_tests(unittest.TestLoader(), None, None)
        self.assertEqual(suite.countTestCases(), 302)
    def test_registry17_exact(self):
        ids = [i for v in conftest.RESIDUALS.values() for i in v]
        self.assertEqual(len(ids), 17)
        self.assertEqual(len(conftest.RESIDUALS), 4)

if __name__ == "__main__":
    unittest.main()
