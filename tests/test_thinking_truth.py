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
        src = [{"id": "S1", "title": "AI agents", "url": "https://example.com/a",
                "publisher": "example.com", "date": "", "kind": "web",
                "text": "Agents plan and act with tools. " * 20, "snippet": ""},
               {"id": "S2", "title": "Agents wiki", "url": "https://example.com/b",
                "publisher": "Wikipedia", "date": "", "kind": "encyclopedia",
                "text": "An agent perceives and acts. " * 20, "snippet": ""},
               {"id": "S3", "title": "Agents news", "url": "https://example.com/c",
                "publisher": "news", "date": "", "kind": "news",
                "text": "Deployments grew this year. " * 20, "snippet": ""}]
        report = ("# AI Agents\n\n## Executive summary\nAgents act [S1][S2][S3].\n\n"
                  "## Findings\n- They plan [S1].\n\n## Evidence\nSources agree [S2].\n\n"
                  "## Disagreements\nNone material [S3].\n\n## Gaps\nCosts unclear [S1].\n\n"
                  "## Implications\nPilot carefully [S2].\n\n## Follow-up questions\n"
                  "- What do they cost?\n\n## Sources\n- [S1] a\n- [S2] b\n- [S3] c\n"
                  + "Synthesis sentence with judgement and context. " * 30)
        orig_c, orig_g = app._research_collect, app.groq_chat
        app._research_collect = lambda topic: (src, ["web", "wikipedia"])
        app.groq_chat = lambda me, msg, max_tokens=800: report
        try:
            d = app.chat("Research desk: document AI agents, cite sources")
        finally:
            app._research_collect, app.groq_chat = orig_c, orig_g
        th = d["thinking"]
        for marker in ("Plan", "Decisions", "Commands actually run",
                       "Depth", "Model thought summary"):
            self.assertIn(marker, th)
        self.assertIn("research.sources", th)

    def test_research_blocked_never_claimed_complete(self):
        orig = app._research_collect
        app._research_collect = lambda topic: (_ for _ in ()).throw(
            RuntimeError("net down"))
        try:
            d = app.chat("Research desk: document the Killers touring")
        finally:
            app._research_collect = orig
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
