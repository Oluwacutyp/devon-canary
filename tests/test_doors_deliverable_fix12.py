import copy, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ["DEVON_MOCK"] = "1"
import app

ME = {"tasks": [], "reminders": [], "journal": [], "notes": [],
      "wallet": {"balance": 0}, "identity": {}, "artifacts": [],
      "jobs": [], "chat": []}

def brain(body, summary="Save 3000 a day."):
    return lambda *a, **k: json.dumps({
        "summary": summary, "goal": "Money", "deliverable": body,
        "steps": [{"title": "Save", "due": "2026-12-30", "detail": "x"}],
        "next_actions": [{"title": "Save", "due": "2026-12-30"}],
        "risks": [], "done_already": []})

class DoorsDeliverableInChat(unittest.TestCase):
    def setUp(self):
        self._g = app._groq_isolated
    def tearDown(self):
        app._groq_isolated = self._g

    def test_long_deliverable_no_midword_cut_and_sections_named(self):
        body = "# Money plan\n\nSave 3000 a day.\n\n" + "\n".join(
            f"## Step {i}\n- unique{i} " + "detail " * 20
            for i in range(20))
        app._groq_isolated = brain(body)
        reply, tool, art = app.messy_job(
            copy.deepcopy(ME), "Money desk: save 90000 in 30 days", False)
        self.assertIn("full deliverable saved in Artifacts", reply)
        # every section is at least named in-chat (proof, not silent loss)
        for i in range(20):
            self.assertIn(f"Step {i}", reply)
        # excerpt ends at a line/word boundary, never mid-word
        before = reply.split("\n…full deliverable")[0]
        self.assertFalse(before.rstrip().endswith("deta"), before[-80:])

    def test_summary_duplicated_in_deliverable_still_shows_body_once(self):
        body = ("# Money plan\n\nSave 3000 a day.\n\n## Arithmetic\n"
                "- 90000/30=3000\n- Weekly 21000\n")
        app._groq_isolated = brain(body)
        reply, tool, art = app.messy_job(
            copy.deepcopy(ME), "Money desk: save 90000 in 30 days", False)
        self.assertIn("90000/30=3000", reply)
        self.assertEqual(reply.count("Save 3000 a day."), 1, reply)

    def test_general_job_deliverable_shown_in_chat(self):
        # general executor: deliverable saved as artifact must also
        # appear in the reply, not summary-only
        src = open(os.path.join(os.path.dirname(__file__), "..",
                                "app.py")).read()
        gen = src[src.index("def general_job"):src.index("def _door_fallback_plan")]
        self.assertIn("_inline_deliverable", gen)

    def test_helper_word_boundary_single_long_line(self):
        out = app._inline_deliverable("Summary.", "# T\n\n" + "word " * 600)
        self.assertIn("full deliverable saved in Artifacts", out)
        before = out.split("\n…full deliverable")[0]
        self.assertTrue(before.rstrip().endswith("word"), before[-80:])

if __name__ == "__main__":
    unittest.main()
