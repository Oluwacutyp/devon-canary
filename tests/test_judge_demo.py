import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class JudgeDemo(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
    def test_explicit_task_not_messy_job(self):
        d = app.chat("remember that I am testing Devon for the first time")
        sid = d["state"]["session"]
        d = app.chat("add task: try the messy job below", sid)
        self.assertIsNone(d["job"], d)
        self.assertIn("try the messy job below",
                      [t["text"] for t in d["state"]["tasks"]])
        self.assertEqual(d["state"]["judge_run"]["progress"], "2/5")
    def test_explicit_commands_with_job_words_stay_simple(self):
        d = app.chat("note: budget plan for the messy research desk")
        self.assertIsNone(d["job"], d)
        sid = d["state"]["session"]
        d = app.chat("remind me to plan my budget tomorrow", sid)
        self.assertIsNone(d["job"], d)
    def test_show_proof_prominent(self):
        d = app.chat("Do my day: plan my tomorrow around deep work")
        sid = d["state"]["session"]; receipt = d["job"]["receipt"]
        d = app.chat("show proof", sid)
        self.assertIn(receipt, d["reply"])
        self.assertIn("Verify", d["reply"])
        self.assertIn("Artifacts", d["reply"])
    def test_landing_share_export_and_judge_label(self):
        for marker in ("60-second judge run", 'id="sharedemo"',
                       'id="exportdemo"', "Share demo", "Export demo"):
            self.assertIn(marker, app.HTML)
    def test_empty_states_actionable(self):
        for marker in ("No tasks yet — add one below",
                       "Nothing remembered yet"):
            self.assertIn(marker, app.HTML)
    def test_readme_judge_instructions_current(self):
        readme = open(os.path.join(os.path.dirname(
            os.path.dirname(os.path.abspath(__file__))),
            "README.md")).read()
        for marker in ("Judge in 60 seconds", "Groq", "Telegram",
                       "offline", "image", "support"):
            self.assertIn(marker, readme)
        self.assertNotIn("stays disabled until", readme)
        self.assertNotIn("weather in Ikere-Ekiti", readme)

if __name__ == "__main__":
    unittest.main()
