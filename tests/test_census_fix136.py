import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix136.json"))
sys.path.insert(0, str(ROOT))
import app  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
import conftest  # noqa: E402

class Fix136(unittest.TestCase):
    def test_brain_status_exact_groq_first_no_hijack(self):
        r = app.chat("brain status", session="fix136a")
        self.assertEqual(r["tool"], "demo.brain")
        self.assertIn("Groq primary", r["reply"])
        self.assertIn("live=False", r["reply"])
        self.assertNotIn("Gemini primary", r["reply"])
        r2 = app.chat("brain status of my rent task", session="fix136a")
        self.assertNotEqual(r2["tool"], "demo.brain")
    def test_brain_probe_honest_not_live(self):
        r = app.chat("brain probe", session="fix136b")
        self.assertEqual(r["tool"], "demo.brain")
        self.assertIn("live=False", r["reply"])
        self.assertFalse(r["state"]["brain"]["live"])
    def test_registry17_exact_superseded(self):
        ids = [i for v in conftest.RESIDUALS.values() for i in v]
        self.assertEqual(len(ids), 17)
        self.assertEqual(len(conftest.RESIDUALS), 4)
    def test_packet_refresh_fix136(self):
        pkt = (ROOT / "docs" / "SUBMISSION-PACKET.md").read_text()
        self.assertIn("Refresh audit (fix136", pkt)
        self.assertIn("submit_allowed: false", pkt)
        self.assertIn("205 commits ahead", pkt)

if __name__ == "__main__":
    unittest.main()
