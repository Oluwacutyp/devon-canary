import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix145.json"))
sys.path.insert(0, str(ROOT))
import app  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
import conftest  # noqa: E402
import fyp  # noqa: E402
from datetime import date  # noqa: E402

SURF = {"brain": "demo.brain", "operator": "demo.operator",
        "submission": "demo.submission", "entry": "demo.entry",
        "evidence": "demo.evidence", "rehearsal": "demo.rehearsal",
        "demo": "demo.script", "automation": "automation.status"}
FORMS = ("the {s} status", "{s}'s status", "{s}-status",
         "{s}/status", "{s}: status", "status of {s}",
         "status {s}", "the status of {s}", "{s} statuses",
         "show the {s} status", "open the {s}", "the {s}",
         "({s} status)", "go to {s}", "goto {s}",
         "launch {s}", "run {s}", "start {s}",
         "what is {s} status", "what is the {s} status")

class Fix145(unittest.TestCase):
    def test_variant_forms_a(self):
        for form in FORMS[:10]:
            for s, tool in SURF.items():
                q = form.format(s=s)
                r = app.chat(q, session="fix145a")
                self.assertEqual(r["tool"], tool, q)
                self.assertTrue(
                    "live=false" in r["reply"] or
                    "live=False" in r["reply"] or
                    "recorded_signed_receipt=False" in r["reply"], q)
    def test_variant_forms_b(self):
        for form in FORMS[10:]:
            for s, tool in SURF.items():
                q = form.format(s=s)
                self.assertEqual(
                    app.chat(q, session="fix145b")["tool"], tool, q)
    def test_variant_suffix_family(self):
        for suf in ("console", "model", "readiness", "dashboard"):
            for s, tool in SURF.items():
                for q in (f"the {s} {suf}", f"{s}-{suf}",
                          f"{suf} of {s}", f"show the {s} {suf}"):
                    self.assertEqual(
                        app.chat(q, session="fix145c")["tool"],
                        tool, q)
    def test_brain_variant_honesty(self):
        for q in ("the brain status", "brain-status",
                  "status of brain", "run brain"):
            r = app.chat(q, session="fix145d")
            self.assertEqual(r["tool"], "demo.brain", q)
            self.assertIn("Groq primary", r["reply"], q)
            self.assertIn("never by fallback", r["reply"], q)
    def test_suffixed_not_hijacked(self):
        for q, tool in (("brain surface please", "demo.brain"),
                        ("show brain status please", "demo.brain"),
                        ("the operator menu of my rent task",
                         "demo.operator"),
                        ("run demo of my rent task",
                         "demo.script")):
            self.assertNotEqual(
                app.chat(q, session="fix145e")["tool"], tool, q)
    def test_grad_year_future_minor(self):
        base = {"subject": "other", "documented_consent": True,
                "expiry": f"{date.today().year + 1}-06-01",
                "scope": ["narration"]}
        y = date.today().year
        for extra in ({"grad_year": y + 3}, {"class_of": y + 1},
                      {"grad_year": str(y + 2)}):
            with self.assertRaises(ValueError):
                fyp.fyp_action("voice_clone_consent",
                               {**base, **extra})
        with self.assertRaises(ValueError):
            fyp.fyp_action(
                "voice_clone_consent",
                {**base, "scope": [f"class of {y + 3} voice"]})
        fyp.fyp_action("voice_clone_consent",
                       {**base, "grad_year": y - 10})
    def test_registry_unchanged(self):
        ids = [i for v in conftest.RESIDUALS.values() for i in v]
        self.assertEqual(len(ids), 17)
        self.assertEqual(len(conftest.RESIDUALS), 4)

if __name__ == "__main__":
    unittest.main()
