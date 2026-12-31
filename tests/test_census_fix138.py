import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix138.json"))
sys.path.insert(0, str(ROOT))
import app  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
import conftest  # noqa: E402

class Fix138(unittest.TestCase):
    def test_exact_health_doors_honest(self):
        cases = {"brain health": "demo.brain",
                 "operator health": "demo.operator",
                 "submission health": "demo.submission",
                 "entry health": "demo.entry",
                 "evidence health": "demo.evidence",
                 "rehearsal health": "demo.rehearsal",
                 "demo health": "demo.script",
                 "automation health": "automation.status"}
        for q, tool in cases.items():
            r = app.chat(q, session="fix138a")
            self.assertEqual(r["tool"], tool, q)
            self.assertTrue("live=false" in r["reply"] or
                            "live=False" in r["reply"] or
                            "recorded_signed_receipt=False"
                            in r["reply"], q)
    def test_exact_probe_doors_honest(self):
        cases = {"operator probe": "demo.operator",
                 "submission probe": "demo.submission",
                 "entry probe": "demo.entry",
                 "evidence probe": "demo.evidence",
                 "rehearsal probe": "demo.rehearsal",
                 "demo probe": "demo.script",
                 "automation probe": "automation.status"}
        for q, tool in cases.items():
            r = app.chat(q, session="fix138a")
            self.assertEqual(r["tool"], tool, q)
    def test_suffixed_not_hijacked(self):
        r = app.chat("brain health please", session="fix138b")
        self.assertNotEqual(r["tool"], "demo.brain")
        r = app.chat("operator health of my rent task",
                     session="fix138b")
        self.assertNotEqual(r["tool"], "demo.operator")
        r = app.chat("demo probe of my rent task",
                     session="fix138b")
        self.assertNotEqual(r["tool"], "demo.script")
    def test_brain_health_groq_first_never_fallback(self):
        r = app.chat("brain health", session="fix138c")
        self.assertIn("Groq primary", r["reply"])
        self.assertIn("live=False", r["reply"])
        self.assertIn("never by fallback", r["reply"])
    def test_registry17_exact_superseded(self):
        ids = [i for v in conftest.RESIDUALS.values() for i in v]
        self.assertEqual(len(ids), 17)
        self.assertEqual(len(conftest.RESIDUALS), 4)

if __name__ == "__main__":
    unittest.main()
