import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix144.json"))
sys.path.insert(0, str(ROOT))
import app  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
import conftest  # noqa: E402

SURF = {"brain": "demo.brain", "operator": "demo.operator",
        "submission": "demo.submission", "entry": "demo.entry",
        "evidence": "demo.evidence", "rehearsal": "demo.rehearsal",
        "demo": "demo.script", "automation": "automation.status"}
DONE24 = ("status", "probe", "health", "check", "verify", "audit",
          "readiness", "report", "summary", "gate", "proof",
          "verdict", "state", "info", "details", "overview",
          "panel", "board", "card", "dashboard", "console",
          "page", "view", "screen")
NEW = ("surface", "door", "route", "tool", "mode", "help",
       "guide", "manual", "docs", "about", "intro", "menu",
       "home", "center", "centre", "hub", "desk", "office",
       "section", "tab", "window", "snapshot", "preview",
       "plan", "steps", "walkthrough", "tour", "brief",
       "briefing", "digest", "log", "history", "record",
       "notes", "data", "metrics", "stats", "monitor",
       "diagnostics", "results", "score", "review",
       "settings", "config", "profile", "interface",
       "layout", "model")

class Fix144(unittest.TestCase):
    def test_new_suffix_family_a(self):
        for suf in NEW[:24]:
            for s, tool in SURF.items():
                q = f"{s} {suf}"
                r = app.chat(q, session="fix144a")
                self.assertEqual(r["tool"], tool, q)
                self.assertTrue(
                    "live=false" in r["reply"] or
                    "live=False" in r["reply"] or
                    "recorded_signed_receipt=False" in r["reply"], q)
    def test_new_suffix_family_b(self):
        for suf in NEW[24:]:
            for s, tool in SURF.items():
                q = f"{s} {suf}"
                self.assertEqual(
                    app.chat(q, session="fix144b")["tool"], tool, q)
    def test_bare_and_prefixed_exact(self):
        for s, tool in SURF.items():
            for q in (s, f"show {s}", f"open {s}", f"check {s}",
                      f"view {s}", f"display {s}",
                      f"show {s} status", f"open {s} console"):
                self.assertEqual(
                    app.chat(q, session="fix144c")["tool"], tool, q)
    def test_punctuation_and_brain_model(self):
        for q in ("brain status?", "operator console!",
                  "demo screen.", "brain model"):
            r = app.chat(q, session="fix144d")
            self.assertIn(r["tool"],
                          ("demo.brain", "demo.operator",
                           "demo.script"), q)
        r = app.chat("brain model", session="fix144d")
        self.assertIn("Groq primary", r["reply"])
        self.assertIn("never by fallback", r["reply"])
    def test_suffixed_not_hijacked(self):
        for q, tool in (("brain surface please", "demo.brain"),
                        ("operator menu of my rent task",
                         "demo.operator"),
                        ("demo home of my rent task",
                         "demo.script"),
                        ("show brain status please", "demo.brain")):
            self.assertNotEqual(
                app.chat(q, session="fix144e")["tool"], tool, q)
    def test_family_complete_disjoint(self):
        self.assertEqual(len(DONE24), 24)
        self.assertEqual(len(NEW), 48)
        self.assertFalse(set(DONE24) & set(NEW))
        ids = [i for v in conftest.RESIDUALS.values() for i in v]
        self.assertEqual(len(ids), 17)
        self.assertEqual(len(conftest.RESIDUALS), 4)

if __name__ == "__main__":
    unittest.main()
