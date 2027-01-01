import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix156.json"))
os.environ["DEVON_MOCK"] = "1"
sys.path.insert(0, str(ROOT))
import app  # noqa: E402

class Fix156(unittest.TestCase):
    def test_nav_aliases(self):
        cases = {}
        for surf in ("search", "inbox", "notifications",
                     "alerts", "music", "health", "about",
                     "version", "ping"):
            for form in (surf, "show " + surf,
                         "open " + surf, surf + " status"):
                cases[form] = surf + ".show"
        cases["show status"] = "status.show"
        cases["system status"] = "status.show"
        for q, tool in cases.items():
            r = app.chat(q)
            self.assertEqual(r.get("tool"), tool, q)
            self.assertIn("partial", str(r.get("reply")).lower(), q)
            self.assertIn("live=false", str(r.get("reply")), q)
            self.assertTrue((r.get("state") or {}).get("session"), q)
    def test_delegates(self):
        self.assertEqual(app.chat("show help").get("tool"), "help")
        self.assertEqual(app.chat("open help").get("tool"), "help")
        self.assertEqual(app.chat("show games").get("tool"), "game.hub")
        self.assertEqual(app.chat("open games").get("tool"), "game.hub")
        self.assertEqual(app.chat("show game").get("tool"), "game.hub")
        self.assertEqual(app.chat("open calendar").get("tool"), "briefing")
    def test_suffixed_unchanged(self):
        for q in ("inbox please", "ping please"):
            self.assertEqual(app.chat(q).get("tool"), "fallback", q)
        self.assertEqual(app.chat("home").get("tool"), "home.show")
        self.assertEqual(app.chat("show doors").get("tool"), "doors.show")

if __name__ == "__main__":
    unittest.main()
