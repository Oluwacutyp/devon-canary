import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix157.json"))
os.environ["DEVON_MOCK"] = "1"
sys.path.insert(0, str(ROOT))
import app  # noqa: E402

class Fix157(unittest.TestCase):
    def test_nav_aliases(self):
        cases = {}
        for surf in ("contacts", "photos", "camera",
                     "voice", "store", "maps", "money",
                     "research"):
            for form in (surf, "show " + surf,
                         "open " + surf, surf + " status"):
                cases[form] = surf + ".show"
        for form in ("system", "show system",
                     "open system", "open status"):
            cases[form] = "status.show"
        for q, tool in cases.items():
            r = app.chat(q)
            self.assertEqual(r.get("tool"), tool, q)
            self.assertIn("partial", str(r.get("reply")).lower(), q)
            self.assertIn("live=false", str(r.get("reply")), q)
            self.assertTrue((r.get("state") or {}).get("session"), q)
    def test_delegates(self):
        self.assertEqual(app.chat("show wallet").get("tool"), "wallet")
        self.assertEqual(app.chat("wallet status").get("tool"), "wallet")
        self.assertEqual(app.chat("show shop").get("tool"), "game.shop")
        self.assertEqual(app.chat("open proof").get("tool"), "proof.drawer")
        self.assertEqual(app.chat("proof status").get("tool"), "proof.drawer")
        self.assertEqual(app.chat("games status").get("tool"), "game.hub")
        self.assertEqual(app.chat("open reminders").get("tool"), "briefing")
    def test_suffixed_unchanged(self):
        for q in ("contacts please", "money please"):
            self.assertEqual(app.chat(q).get("tool"), "fallback", q)
        self.assertEqual(app.chat("home").get("tool"), "home.show")
        self.assertEqual(app.chat("show doors").get("tool"), "doors.show")
        packet = (ROOT / "SUBMISSION-PACKET.md").read_text()
        self.assertIn("Refresh audit (fix157", packet)
        self.assertIn("f24b251b7cf02bd759675baacf01d697b6f5950c", packet)
        self.assertIn("223 commits ahead", packet)
        self.assertIn("`submit_allowed: false`, `live: false` unchanged; nothing posted or submitted.", packet)

if __name__ == "__main__":
    unittest.main()
