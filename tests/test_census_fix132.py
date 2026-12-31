import os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest

# fix132: registry 56 xfail cluster (Merlin hardest). Honest
# surfaces that already existed in part were completed:
# automation readiness sub-surface + chat door (2 ids),
# demo_script beats/blockers/preflight + aliases (3 ids),
# rehearsal surface + chat door (5 ids; packet_beats stays
# registered, current packet beats are the newer spec).
# Registry 56 -> 47 ids, 7 files. Automation wake id stays
# (sprites-cron source is the newer pinned spec). A11y shell,
# brain runtime/fallback, demo_polish, toolbirth remain
# registered superseded, not resurrected.

class Fix132(unittest.TestCase):
    def test_registry_47_after_closures(self):
        self.assertEqual(len(conftest.RESIDUALS), 7)
        ids = [i for v in conftest.RESIDUALS.values() for i in v]
        self.assertEqual(len(ids), 38)
        self.assertEqual(
            len(conftest.RESIDUALS[
                "test_automation_readiness.py"]), 1)
        self.assertEqual(
            conftest.RESIDUALS["test_rehearsal.py"],
            ["tests/test_rehearsal.py::RehearsalSurface::"
             "test_packet_beats_canonical"])
        self.assertEqual(
            len(conftest.RESIDUALS[
                "test_demo_evidence_a11y.py"]), 3)

    def test_demo_script_and_rehearsal_surfaces(self):
        import app
        ds = app._demo_script(app._blank(), False)
        self.assertEqual(ds["version"], "demo-script-v1")
        self.assertEqual([b["t"] for b in ds["beats"]],
                         ["0-12s", "12-24s", "24-38s",
                          "38-50s", "50-60s"])
        self.assertEqual(ds["demo_ready"], not ds["blockers"])
        self.assertIn("?demo=1", " ".join(ds["preflight"]))
        rh = app._rehearsal_surface(app._blank(), False)
        self.assertFalse(rh["recorded_in_app"])
        self.assertFalse(rh["demo_ready"])
        self.assertIn("not video", rh["honest"])
        own = app._rehearsal_surface(app._blank(), True)
        self.assertIn("never here", own["honest"])
        st = app.personal_state("")
        self.assertEqual(st["demo_script"]["beats"][0]["t"],
                         "0-12s")
        self.assertEqual(st["rehearsal"]["version"],
                         "rehearsal-recorder-v1")

    def test_chat_doors(self):
        import app
        for phrase in ("judge script", "60 second script",
                       "demo evidence"):
            self.assertEqual(app.chat(phrase)["tool"],
                             "demo.script", phrase)
        d = app.chat("rehearsal")
        self.assertEqual(d["tool"], "demo.rehearsal")
        self.assertIn("plan, not a recording", d["reply"])
        a = app.chat("automation status")
        self.assertIn("Automation:", a["reply"])
        self.assertIn("Next hand step", a["reply"])
        au = a["state"]["proof"]["automation"]
        self.assertEqual(au["readiness"]["version"],
                         "automation-readiness-v1")
        self.assertFalse(au["readiness"]["live"])

if __name__ == "__main__":
    unittest.main()
