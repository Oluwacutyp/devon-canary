import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix155.json"))
os.environ["DEVON_MOCK"] = "1"
sys.path.insert(0, str(ROOT))
import app  # noqa: E402

class Fix155(unittest.TestCase):
    def test_nav_aliases(self):
        cases = {}
        for surf in ("profile", "memory", "files", "menu",
                     "chats", "history"):
            for form in (surf, "show " + surf,
                         "open " + surf, surf + " status"):
                cases[form] = surf + ".show"
        for q, tool in cases.items():
            r = app.chat(q)
            self.assertEqual(r.get("tool"), tool, q)
            self.assertIn("partial", str(r.get("reply")).lower(), q)
            self.assertIn("live=false", str(r.get("reply")), q)
            self.assertTrue((r.get("state") or {}).get("session"), q)
    def test_show_notes_goals_delegate(self):
        self.assertEqual(app.chat("show notes").get("tool"), "notes.read")
        self.assertEqual(app.chat("open notes").get("tool"), "notes.read")
        self.assertEqual(app.chat("show goals").get("tool"), "goals.read")
        self.assertEqual(app.chat("open goals").get("tool"), "goals.read")
    def test_packet_refresh_and_suffixed(self):
        pkt = (ROOT / "SUBMISSION-PACKET.md").read_text()
        self.assertIn("Refresh audit (fix155", pkt)
        self.assertIn("e1654432bf3a131dadf0153c6ccc225061947934", pkt)
        self.assertIn("551 pass / 5 fail / 30 zero", pkt)
        self.assertIn("221 commits ahead", pkt)
        self.assertIn("<FILL:", pkt)
        for q in ("profile please", "menu please", "chats please"):
            self.assertEqual(app.chat(q).get("tool"), "fallback", q)
        self.assertEqual(app.chat("home").get("tool"), "home.show")
        self.assertEqual(app.chat("show doors").get("tool"), "doors.show")

if __name__ == "__main__":
    unittest.main()
