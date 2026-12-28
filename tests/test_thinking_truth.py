import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class ThinkingTruth(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)

    def test_plain_route_thinking_names_no_fake_command(self):
        d = app.chat("calc 12*8")
        th = d["thinking"]
        self.assertIn("Commands actually run", th)
        self.assertIn("calc", th)
        self.assertNotIn("real tool result above", th)

    def test_greeting_thinking_honest_no_tools(self):
        d = app.chat("hello")
        self.assertIn("No tools or commands ran", d["thinking"])

    def test_messy_research_thinking_has_decisions_depth_commands(self):
        d = app.chat("Research desk: document AI agents, cite sources")
        th = d["thinking"]
        for marker in ("Plan", "Decisions", "Commands actually run",
                       "Depth", "Model thought summary"):
            self.assertIn(marker, th)
        self.assertIn("research.sources", th)

    def test_research_blocked_never_claimed_complete(self):
        orig = app.tool_research
        app.tool_research = lambda topic: (_ for _ in ()).throw(
            RuntimeError("net down"))
        try:
            d = app.chat("Research desk: document the Killers touring")
        finally:
            app.tool_research = orig
        self.assertIn("blocked", d["thinking"].lower())
        self.assertNotIn("✓ research.sources", d["thinking"])
        job = d["job"] or {}
        self.assertIn(job.get("status"), ("partial", "blocked"))
        self.assertIn("did not run", (d["reply"] + d["thinking"]).lower()
                      .replace("didn't", "did not"))

    def test_general_job_thinking_args_why_ms(self):
        d = app.chat("task: calculate 123*45 and save a note with it")
        th = d["thinking"]
        self.assertIn("Commands actually run", th)
        self.assertIn("ms", th)
        self.assertIn("Decisions", th)

    def test_health_marker(self):
        src = open(app.__file__).read()
        self.assertIn('"thinking_truth":', src)

if __name__ == "__main__":
    unittest.main()
