import os, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DEVON_MOCK", "1")
os.environ.setdefault("DEVON_HOME",
                      tempfile.mktemp(suffix="-fix133.json"))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: E402

# fix133: registry 47 next cluster (Merlin hardest).
# Toolbirth organ existed in part (birth/run/undo/delete
# cycle passed) but breaker routes were missing: bare run
# slug, undo exact target, forget my tool, create slug,
# invalid slug, Bearer/github_pat secret shapes, run rule
# guard, birth_plan exact-kind/day-cap/fraction, junk
# registry sanitising, tamper wording, refused tool name.
# 9 toolbirth ids close; UI shell marker stays registered
# (shell high-radius). Registry 47 -> 38 ids, 7 files.
# Brain/demo_polish/a11y/automation-wake/packet-beats
# remain registered superseded, not resurrected.

class Fix133(unittest.TestCase):
    def test_registry_38_after_toolbirth(self):
        self.assertEqual(len(conftest.RESIDUALS), 7)
        ids = [i for v in conftest.RESIDUALS.values()
               for i in v]
        self.assertEqual(len(ids), 38)
        self.assertEqual(
            conftest.RESIDUALS["test_toolbirth.py"],
            ["tests/test_toolbirth.py::ToolBirth::"
             "test_ui_and_health_markers"])

    def test_birth_plan_traps(self):
        import app
        self.assertEqual(
            app.birth_plan("birth stale_issues tool")[0],
            "stale_issues")
        self.assertEqual(
            app.birth_plan(
                "birth a tool that flags stale repos "
                "1000 days")[1], "repo_health_365d")
        with self.assertRaises(ValueError):
            app.birth_plan(
                "birth a tool that flags stale repos "
                "30.5 days")

    def test_toolbirth_breaker_routes(self):
        import app
        if os.path.exists(app.HOME_FILE):
            os.remove(app.HOME_FILE)
        r = app.chat("birth a tool that flags stale repos")
        sid = r["state"]["session"]
        self.assertIn("Ran repo_health_30d",
                      app.chat("run repo_health_30d",
                               sid)["reply"])
        bad = app.chat("run tool repo_health_30d.py", sid)
        self.assertIn("Invalid tool name", bad["reply"])
        u = app.chat("undo tool repo_health_90d", sid)
        self.assertIn("Nothing undoable", u["reply"])
        self.assertEqual(len(u["state"]["tools"]), 1)
        app.chat("never run my tools without asking", sid)
        self.assertEqual(
            app.chat("run tool repo_health_30d",
                     sid)["tool"], "rules.blocked")
        f = app.chat("forget my tool repo_health_30d", sid)
        self.assertEqual(f["state"]["tools"], [])
        u2 = app.chat(
            "birth a tool that teleports sandwiches")
        self.assertEqual(u2["tool"], "tool.birth.refused")

    def test_secret_shapes_refused(self):
        import app
        for msg in (
                "birth a tool that flags stale repos "
                "Bearer abcdefghijklmnop",
                "birth a tool that flags stale repos "
                "github_pat_11ABCDEFG0xyz"):
            r = app.chat(msg)
            self.assertEqual(r["tool"],
                             "memory.refused-secret", msg)
            self.assertEqual(r["state"]["tools"], [])

if __name__ == "__main__":
    unittest.main()
