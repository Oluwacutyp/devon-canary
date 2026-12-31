import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix139.json"))
sys.path.insert(0, str(ROOT))
import app  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
import conftest  # noqa: E402

SURF = {"brain": "demo.brain", "operator": "demo.operator",
        "submission": "demo.submission", "entry": "demo.entry",
        "evidence": "demo.evidence", "rehearsal": "demo.rehearsal",
        "demo": "demo.script", "automation": "automation.status"}

class Fix139(unittest.TestCase):
    def test_exact_check_verify_audit_doors(self):
        for suf in ("check", "verify", "audit"):
            for s, tool in SURF.items():
                q = f"{s} {suf}"
                r = app.chat(q, session="fix139a")
                self.assertEqual(r["tool"], tool, q)
                self.assertTrue(
                    "live=false" in r["reply"] or
                    "live=False" in r["reply"] or
                    "recorded_signed_receipt=False" in r["reply"], q)
    def test_brain_check_groq_never_fallback(self):
        r = app.chat("brain check", session="fix139b")
        self.assertIn("Groq primary", r["reply"])
        self.assertIn("never by fallback", r["reply"])
    def test_suffixed_not_hijacked(self):
        for q, tool in (("brain check please", "demo.brain"),
                        ("operator audit of my rent task",
                         "demo.operator"),
                        ("demo verify of my rent task",
                         "demo.script")):
            self.assertNotEqual(
                app.chat(q, session="fix139c")["tool"], tool, q)
    def test_packet_refresh_fix139(self):
        p = (ROOT / "docs" / "SUBMISSION-PACKET.md").read_text()
        self.assertIn("Refresh audit (fix139", p)
        self.assertIn("256ee036a429a1edcbe3a6136da921c36dd4ebce", p)
        self.assertIn("208 commits ahead", p)
        self.assertIn("`submit_allowed: false`", p)
        self.assertIn("`live: false`", p)
        self.assertIn("FILL", p)
    def test_registry17_exact(self):
        ids = [i for v in conftest.RESIDUALS.values() for i in v]
        self.assertEqual(len(ids), 17)
        self.assertEqual(len(conftest.RESIDUALS), 4)

if __name__ == "__main__":
    unittest.main()
