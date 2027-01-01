import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix153.json"))
os.environ["DEVON_MOCK"] = "1"
sys.path.insert(0, str(ROOT))
import app  # noqa: E402

class Fix153(unittest.TestCase):
    def test_ui_nav_aliases(self):
        cases = {
            "home": "home.show", "show home": "home.show",
            "open home": "home.show", "home status": "home.show",
            "today": "today.show", "today board": "today.show",
            "show today": "today.show",
            "show today board": "today.show",
            "open today": "today.show",
            "open today board": "today.show",
            "today board status": "today.show",
            "settings": "settings.show",
            "show settings": "settings.show",
            "open settings": "settings.show",
            "settings status": "settings.show",
            "artifacts": "artifacts.show",
            "show artifacts": "artifacts.show",
            "open artifacts": "artifacts.show",
            "artifacts status": "artifacts.show",
        }
        for q, tool in cases.items():
            r = app.chat(q)
            self.assertEqual(r.get("tool"), tool, q)
            reply = str(r.get("reply"))
            self.assertIn("partial", reply.lower(), q)
            self.assertIn("live=false", reply, q)
            self.assertTrue((r.get("state") or {}).get("session"), q)

    def test_surface_facts_from_state(self):
        r = app.chat("settings")
        self.assertIn("aurora", str(r.get("reply")))
        r = app.chat("artifacts")
        self.assertIn("0 artifact", str(r.get("reply")))
        r = app.chat("today board")
        self.assertIn("next move", str(r.get("reply")).lower())

    def test_suffixed_delegate_unchanged(self):
        for q in ("home please", "settings please",
                  "today please", "artifacts please"):
            self.assertEqual(app.chat(q).get("tool"),
                             "fallback", q)
        self.assertEqual(app.chat("today status").get("tool"),
                         "briefing")
        self.assertEqual(app.chat("show doors").get("tool"),
                         "doors.show")
        self.assertEqual(app.chat("coding").get("tool"),
                         "coding.show")

if __name__ == "__main__":
    unittest.main()
