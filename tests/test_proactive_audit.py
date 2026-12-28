"""Proactive audit: detection defaults, neutral coins, due dates,
stale door prompts, empty-state CTAs. Owner should not have to prompt
for obvious defaults."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

HTML = app.HTML
SCRIPT = HTML.split("<script>", 1)[1].split("</script>", 1)[0]
BODY = HTML.split("<script>", 1)[0]

class DetectionDefaults(unittest.TestCase):
    def test_browser_timezone_and_language_detected(self):
        self.assertIn("Intl.DateTimeFormat().resolvedOptions().timeZone", SCRIPT)
        self.assertIn("navigator.language", SCRIPT)
        self.assertIn('id="ob-lang"', BODY)
    def test_skip_keeps_detected_defaults(self):
        i = SCRIPT.index('getElementById("ob-skip")')
        self.assertIn("/api/settings", SCRIPT[i:i+600])
    def test_os_theme_and_motion_defaults(self):
        self.assertIn("aurora", HTML)  # owner: no black bg, light default regardless of OS
        self.assertIn("prefers-reduced-motion: reduce", SCRIPT)

class NeutralCoins(unittest.TestCase):
    def test_wallet_not_naira_for_everyone(self):
        self.assertNotIn("Claim daily ₦", BODY)
        self.assertIn("coins", BODY.lower())
        r = app.chat("wallet", session="audit-coins")["reply"]
        self.assertNotIn("₦", r)
        r = app.chat("daily", session="audit-coins")["reply"]
        self.assertNotIn("₦", r)

class TaskDue(unittest.TestCase):
    def test_add_task_with_due(self):
        st = app.tasks_action("add", session="audit-due", text="Ship it",
                              due="2026-12-31")
        t = [x for x in st["tasks"] if x["text"] == "Ship it"][0]
        self.assertEqual(t.get("due"), "2026-12-31")
    def test_due_input_in_ui(self):
        self.assertIn('id="newtaskdue"', SCRIPT)
        self.assertIn('type="date"', SCRIPT)

class DoorsFresh(unittest.TestCase):
    def test_no_stale_hardcoded_door_prompts(self):
        self.assertNotIn("before Jan 1", BODY)
        self.assertNotIn("personal AI agents living on a server", BODY)

class EmptyStates(unittest.TestCase):
    def test_threads_empty_state(self):
        self.assertIn("No chats yet", SCRIPT)
    def test_search_no_hits_has_next_step(self):
        self.assertIn("No hits", HTML)  # unicode-escaped in source
    def test_artifact_search_no_match_distinct(self):
        self.assertIn("No artifacts match", SCRIPT)

if __name__ == "__main__":
    unittest.main()

class BreakerP1(unittest.TestCase):
    def test_logout_optout_recognize(self):
        self.assertIn("devon-recognize", SCRIPT)
    def test_password_bounds_all_paths(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "app.py")).read()
        self.assertNotIn('len(password) < 8', src)
        self.assertNotIn('len(str(new_password or "")) < 8', src)
    def test_case_preserved_and_slots_refuse_overbet(self):
        st = app.chat("add task: Call Dr. Smith", session="audit-case")["state"]
        self.assertTrue(any("Call Dr. Smith" in t["text"] for t in st["tasks"]))
        r = app.chat("slots 999999", session="audit-case")["reply"]
        self.assertTrue("more than your balance" in r or "level cap" in r, r)
    def test_reminder_parses_due(self):
        d = app.chat("remind me tomorrow 9am to call mum", session="audit-rem")
        self.assertIn("call mum", d["reply"])
        st = d["state"]
        rem = st["reminders"][-1]
        self.assertTrue(rem.get("due"), rem)
        self.assertNotIn("tomorrow", rem["text"])
    def test_archive_group_visible(self):
        self.assertIn("Archived", SCRIPT)
    def test_thinking_not_timed_theatre(self):
        self.assertNotIn("Gathered evidence", SCRIPT)
