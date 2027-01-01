import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix149.json"))
os.environ["DEVON_MOCK"] = "1"
sys.path.insert(0, str(ROOT))
import app  # noqa: E402

DOCS = ("ENTRY-READINESS.md", "EVIDENCE-BUNDLE.md",
        "OPERATOR-RUNBOOK.md", "DOORS.md", "DEMO-REHEARSAL.md",
        "SUBMISSION-REHEARSAL.md")
STALE = ("Gemini primary", "Gemini-primary", "Groq fallback",
         "both legs", "Gemini/Groq", "Gemini + Groq",
         "no model key wired yet", "No model key wired yet")

class Fix149(unittest.TestCase):
    def test_submission_docs_groq_primary(self):
        for name in DOCS:
            # fix152: root copies of most docs are untracked
            # (docs/ only in repo, fix149 named); check root
            # only where tracked, docs/ always.
            for rel in (name, "docs/" + name):
                if not (ROOT / rel).exists():
                    assert rel == name, rel
                    continue
                text = " ".join((ROOT / rel).read_text().split())
                for bad in STALE:
                    self.assertNotIn(bad, text, rel + " " + bad)
                self.assertIn("Groq primary", text, rel)
                self.assertIn("never fallback", text, rel)
                self.assertIn("validated Groq receipt", text, rel)

    def test_operator_family_session_key(self):
        for q, tool in (("operator runbook", "demo.operator"),
                        ("submission rehearsal", "demo.submission"),
                        ("entry readiness", "demo.entry"),
                        ("evidence bundle", "demo.evidence")):
            r = app.chat(q)
            self.assertEqual(r["tool"], tool, q)
            self.assertIn("session", r["state"], q)
            self.assertTrue(r["state"]["session"], q)
            # carrying the session forward keeps working
            r2 = app.chat(q, r["state"]["session"])
            self.assertEqual(r2["tool"], tool, q)
            self.assertIn("session", r2["state"], q)

    def test_honesty_flags_unchanged(self):
        for q in ("operator runbook", "submission rehearsal",
                  "entry readiness", "evidence bundle"):
            r = app.chat(q)
            blob = str(r["state"]).lower()
            self.assertNotIn("'live': true", blob, q)
            self.assertNotIn("'submit_allowed': true", blob, q)
            self.assertNotIn("'demo_ready': true", blob, q)

if __name__ == "__main__":
    unittest.main()
