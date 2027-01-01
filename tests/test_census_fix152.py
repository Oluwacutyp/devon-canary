import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix152.json"))
os.environ["DEVON_MOCK"] = "1"
sys.path.insert(0, str(ROOT))
import app  # noqa: E402

class Fix152(unittest.TestCase):
    def test_coding_design_nav_aliases(self):
        for q in ("coding", "coding door", "coding status",
                  "open coding"):
            r = app.chat(q)
            self.assertEqual(r.get("tool"), "coding.show", q)
            self.assertIn("code task", str(r.get("reply")), q)
        for q in ("design", "design door", "design status",
                  "open design"):
            r = app.chat(q)
            self.assertEqual(r.get("tool"), "design.show", q)
            self.assertIn("design brief", str(r.get("reply")), q)

    def test_suffixed_delegate_unchanged(self):
        for q in ("coding please", "design a logo",
                  "show coding", "show design"):
            r = app.chat(q)
            self.assertNotIn("'live': true",
                             str(r.get("state")).lower(), q)
        self.assertEqual(app.chat("show coding").get("tool"),
                         "coding.show")
        self.assertEqual(app.chat("show design").get("tool"),
                         "design.show")
        self.assertEqual(app.chat("coding please").get("tool"),
                         "fallback")

    def test_brain_copy_groq_primary_never_fallback(self):
        for rel in ("README.md", "docs/BRAIN-FALLBACK.md",
                    "tools/operator.py",
                    "tools/evidence_bundle.py"):
            text = (ROOT / rel).read_text()
            low = text.lower()
            self.assertFalse("both legs" in low, rel)
            self.assertFalse("both-legs" in low, rel)
            self.assertFalse("gemini primary" in low, rel)
            self.assertFalse("gemini-primary" in low, rel)
            self.assertIn("groq", low, rel)
            self.assertIn("never fallback", low, rel)

if __name__ == "__main__":
    unittest.main()
