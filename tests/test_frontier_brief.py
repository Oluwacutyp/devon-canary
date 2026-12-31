"""frontier1: ranked proactive brief + approval checkpoints.
Broken before: brief listed first 3 tasks in storage order, ignored
due/overdue/conflicts, no approval gate. Fixed: frontier_brief ranks
overdue>today>soon>undated, surfaces clashes, flags sensitive actions
as needing owner approval, and names one next step."""
import os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime(2026, 12, 31, 9, 0)
ME = {"identity": {"name": "Anu"}, "facts": [{"text": "likes tea", "source": "taught"}],
      "tasks": [
          {"text": "Water plants", "done": False},
          {"text": "Pay rent", "done": False, "due": "2026-12-30"},
          {"text": "Ship demo", "done": False, "due": "2026-12-31"},
          {"text": "Old done thing", "done": True, "due": "2026-12-01"},
          {"text": "planner internal", "done": False, "source": "job:x", "due": "2026-12-01"}],
      "reminders": [
          {"text": "Call mum", "due": "2026-12-31 10:00"},
          {"text": "Dentist", "due": "2026-12-31 10:00"}]}

class FrontierBrief(unittest.TestCase):
    def test_ranking_overdue_first(self):
        b = app.frontier_brief(ME, now=NOW)
        self.assertEqual(b["items"][0]["text"], "Pay rent")
        self.assertEqual(b["items"][0]["bucket"], "overdue")
        self.assertEqual(b["overdue"], 1)
        texts = [i["text"] for i in b["items"]]
        self.assertNotIn("Old done thing", texts)
        self.assertNotIn("planner internal", texts)
        self.assertLess(texts.index("Ship demo"), texts.index("Water plants"))
    def test_conflict_and_approval_and_interrupt(self):
        b = app.frontier_brief(ME, now=NOW)
        self.assertEqual(len(b["conflicts"]), 1)
        self.assertIn("Pay rent", b["approvals"])
        self.assertTrue(b["interrupt"])
        self.assertIn("clash", b["next"])
    def test_empty_plate_no_interrupt(self):
        b = app.frontier_brief({}, now=NOW)
        self.assertEqual(b["open"], 0)
        self.assertFalse(b["interrupt"])
        self.assertIn("messy job", b["next"])
    def test_rendered_brief(self):
        r = app._brief_reply(ME)
        self.assertIn("overdue", r)
        self.assertIn("needs your approval", r)
        self.assertIn("Next:", r)
    def test_chat_brief_route(self):
        st = app.tasks_action("add", session="frontier1", text="Pay rent", due="2020-01-01")
        r = app.chat("brief me", session=st.get("session") or "frontier1")["reply"]
        self.assertIn("Pay rent", r)
        self.assertIn("overdue", r)

if __name__ == "__main__":
    unittest.main()
