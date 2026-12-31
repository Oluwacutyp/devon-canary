import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix140.json"))
sys.path.insert(0, str(ROOT))
import app  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
import conftest  # noqa: E402

SURF = {"brain": "demo.brain", "operator": "demo.operator",
        "submission": "demo.submission", "entry": "demo.entry",
        "evidence": "demo.evidence", "rehearsal": "demo.rehearsal",
        "demo": "demo.script", "automation": "automation.status"}

class Fix140(unittest.TestCase):
    def test_exact_readiness_report_summary_doors(self):
        for suf in ("readiness", "report", "summary"):
            for s, tool in SURF.items():
                q = f"{s} {suf}"
                r = app.chat(q, session="fix140a")
                self.assertEqual(r["tool"], tool, q)
                self.assertTrue(
                    "live=false" in r["reply"] or
                    "live=False" in r["reply"] or
                    "recorded_signed_receipt=False" in r["reply"], q)
    def test_exact_gate_proof_verdict_doors(self):
        for suf in ("gate", "proof", "verdict"):
            for s, tool in SURF.items():
                q = f"{s} {suf}"
                r = app.chat(q, session="fix140b")
                self.assertEqual(r["tool"], tool, q)
                self.assertTrue(
                    "live=false" in r["reply"] or
                    "live=False" in r["reply"] or
                    "recorded_signed_receipt=False" in r["reply"], q)
    def test_brain_report_groq_never_fallback(self):
        r = app.chat("brain report", session="fix140c")
        self.assertIn("Groq primary", r["reply"])
        self.assertIn("never by fallback", r["reply"])
    def test_suffixed_not_hijacked(self):
        for q, tool in (("brain report please", "demo.brain"),
                        ("operator gate of my rent task",
                         "demo.operator"),
                        ("demo verdict of my rent task",
                         "demo.script")):
            self.assertNotEqual(
                app.chat(q, session="fix140d")["tool"], tool, q)
    def test_registry17_exact(self):
        ids = [i for v in conftest.RESIDUALS.values() for i in v]
        self.assertEqual(len(ids), 17)
        self.assertEqual(len(conftest.RESIDUALS), 4)

if __name__ == "__main__":
    unittest.main()
