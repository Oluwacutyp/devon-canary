import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix143.json"))
sys.path.insert(0, str(ROOT))
import app  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
import conftest  # noqa: E402

SURF = {"brain": "demo.brain", "operator": "demo.operator",
        "submission": "demo.submission", "entry": "demo.entry",
        "evidence": "demo.evidence", "rehearsal": "demo.rehearsal",
        "demo": "demo.script", "automation": "automation.status"}

class Fix143(unittest.TestCase):
    def test_exact_console_page_doors(self):
        for suf in ("console", "page"):
            for s, tool in SURF.items():
                q = f"{s} {suf}"
                r = app.chat(q, session="fix143a")
                self.assertEqual(r["tool"], tool, q)
                self.assertTrue(
                    "live=false" in r["reply"] or
                    "live=False" in r["reply"] or
                    "recorded_signed_receipt=False" in r["reply"], q)
    def test_exact_view_screen_doors(self):
        for suf in ("view", "screen"):
            for s, tool in SURF.items():
                q = f"{s} {suf}"
                r = app.chat(q, session="fix143b")
                self.assertEqual(r["tool"], tool, q)
    def test_brain_console_groq_never_fallback(self):
        r = app.chat("brain console", session="fix143c")
        self.assertIn("Groq primary", r["reply"])
        self.assertIn("never by fallback", r["reply"])
    def test_suffixed_not_hijacked(self):
        for q, tool in (("brain console please", "demo.brain"),
                        ("operator page of my rent task",
                         "demo.operator"),
                        ("demo screen of my rent task",
                         "demo.script")):
            self.assertNotEqual(
                app.chat(q, session="fix143d")["tool"], tool, q)
    def test_packet_refresh_fix143(self):
        pkt = (ROOT / "docs" / "SUBMISSION-PACKET.md").read_text()
        self.assertIn("## Refresh audit (fix143,", pkt)
        self.assertIn("ed33691fe23e9984c3323a0f6dc5e15388046b7f", pkt)
        self.assertIn("543 pass / 4 fail / 30 zero", pkt)
        self.assertIn("212 commits ahead", pkt)
        self.assertIn("`submit_allowed: false`, `live: false`", pkt)
    def test_registry17_exact(self):
        ids = [i for v in conftest.RESIDUALS.values() for i in v]
        self.assertEqual(len(ids), 17)
        self.assertEqual(len(conftest.RESIDUALS), 4)

if __name__ == "__main__":
    unittest.main()
