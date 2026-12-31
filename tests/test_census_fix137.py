import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix137.json"))
sys.path.insert(0, str(ROOT))
import app  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
import conftest  # noqa: E402

class Fix137(unittest.TestCase):
    def test_exact_status_doors_honest(self):
        cases = {"operator status": "demo.operator",
                 "submission status": "demo.submission",
                 "entry status": "demo.entry",
                 "evidence status": "demo.evidence",
                 "rehearsal status": "demo.rehearsal",
                 "demo status": "demo.script"}
        for q, tool in cases.items():
            r = app.chat(q, session="fix137a")
            self.assertEqual(r["tool"], tool, q)
            self.assertIn("live=false", r["reply"], q)
    def test_suffixed_not_hijacked(self):
        r = app.chat("operator status of my rent task",
                     session="fix137a")
        self.assertNotEqual(r["tool"], "demo.operator")
        r = app.chat("demo status of my rent task",
                     session="fix137a")
        self.assertNotEqual(r["tool"], "demo.script")
    def test_brain_status_still_groq_first(self):
        r = app.chat("brain status", session="fix137b")
        self.assertEqual(r["tool"], "demo.brain")
        self.assertIn("Groq primary", r["reply"])
        self.assertIn("live=False", r["reply"])
    def test_registry17_exact_superseded(self):
        ids = [i for v in conftest.RESIDUALS.values() for i in v]
        self.assertEqual(len(ids), 17)
        self.assertEqual(len(conftest.RESIDUALS), 4)

if __name__ == "__main__":
    unittest.main()
