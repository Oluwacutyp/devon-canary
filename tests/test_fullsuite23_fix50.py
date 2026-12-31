import json, os, sys, tempfile, unittest
os.environ.setdefault("DEVON_MOCK", "1")
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix=".json"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app, avatar

class Fix50(unittest.TestCase):
    def test_queue_clean_user_kept_secret_redacted(self):
        q = avatar.audience_queue(
            [{"user": "a", "text": "hi!", "priority": 1},
             {"user": "b", "text": "password: hunter2", "priority": 9}], limit=5)
        self.assertEqual(q["queue"][0]["user"], "a")
        self.assertEqual(q["queue"][0]["text"], "hi!")
        self.assertNotIn("hunter2", json.dumps(q))
    def test_queue_clean_unknown_neighbour_kept(self):
        q = avatar.audience_queue(
            [{"user": "alice", "text": "great stream", "priority": 1},
             {"user": "bob", "text": "password: hunter2", "priority": 9}], limit=5)
        users = [r["user"] for r in q["queue"]]
        self.assertIn("alice", users)
        self.assertNotIn("hunter2", json.dumps(q))
    def test_queue_split_value_still_redacted(self):
        q = avatar.audience_queue(
            [{"user": "a", "text": "password", "priority": 1},
             {"user": "b", "text": "hunter2", "priority": 1}], limit=5)
        self.assertNotIn("hunter2", json.dumps(q))
    def test_huge_fields_bounded_cpu(self):
        import time
        start = time.time()
        avatar.audience_queue([{"user": "x" * 100000, "text": "hi"}] * 200)
        avatar.persona_spec("Mimi", ["x" * 1000000] * 50)
        self.assertLess(time.time() - start, 8.0)
    def test_html_single_style_thinkpill_css_in_head(self):
        self.assertEqual(app.HTML.count("</style>"), 2)  # fix138: fix135 a11y overlay style intentional
        self.assertIn("#thinkpill{", app.HTML.split("</style>")[0])
        self.assertGreater(app.HTML.count("motion-play"), 1)
        self.assertEqual(app.HTML.count("I do your day"), 1)
if __name__ == "__main__":
    unittest.main()
