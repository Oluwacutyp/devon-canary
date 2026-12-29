import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class OfflineSupport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        app.OWNER_KEY = "owner-test-key"
    def sess(self):
        return app.personal_state("")["session"]
    def test_support_ticket_lifecycle_and_isolation(self):
        s1, s2 = self.sess(), self.sess()
        r = app.support_action("create", s1, "", {
            "category": "bug", "title": "Voice call mic dead",
            "body": "mic button does nothing on chat page",
            "context": {"page": "chat", "build": "abc", "ua": "Android", "viewport": "390x844", "online": True},
            "screenshot": "data:image/png;base64,iVBORw0KGgo="})
        t = r["ticket"]
        self.assertRegex(t["id"], r"^SUP-[A-Z0-9]{4,}$")
        self.assertEqual(t["status"], "triaged")
        self.assertTrue(t["diagnosis"])  # instant known-fix
        self.assertIn("mic", t["diagnosis"].lower())
        self.assertEqual(t["context"]["page"], "chat")
        self.assertTrue(t["has_screenshot"])
        self.assertNotIn("screenshot", t)  # not echoed in list rows
        # other user cannot see/reply
        self.assertEqual(app.support_action("list", s2, "", {})["tickets"], [])
        with self.assertRaises(ValueError):
            app.support_action("reply", s2, "", {"id": t["id"], "text": "hi"})
        # owner admin gated
        with self.assertRaises(ValueError):
            app.support_action("admin_list", s1, "", {})
        adm = app.support_action("admin_list", "", "owner-test-key", {})
        self.assertEqual(len(adm["tickets"]), 1)
        app.support_action("admin_reply", "", "owner-test-key",
                           {"id": t["id"], "text": "Fixed in next build", "status": "answered"})
        mine = app.support_action("list", s1, "", {})["tickets"][0]
        self.assertEqual(mine["status"], "answered")
        self.assertTrue(any(x["from"] == "support" for x in mine["replies"]))
        app.support_action("close", s1, "", {"id": t["id"]})
        self.assertEqual(app.support_action("list", s1, "", {})["tickets"][0]["status"], "closed")
    def test_support_suggestion_autotriage_duplicate_and_validation(self):
        s = self.sess()
        r = app.support_action("create", s, "", {"title": "Add dark widget",
            "body": "suggestion: please add a widget"})
        self.assertEqual(r["ticket"]["category"], "suggestion")
        r2 = app.support_action("create", s, "", {"title": "Add dark widget",
            "body": "suggestion: please add a widget again"})
        self.assertEqual(r2["ticket"]["id"], r["ticket"]["id"])  # merged duplicate
        with self.assertRaises(ValueError):
            app.support_action("create", s, "", {"title": "", "body": ""})
        with self.assertRaises(ValueError):
            app.support_action("create", s, "", {"title": "x", "body": "y",
                "screenshot": "data:text/html;base64,PHNjcmlwdD4="})
    def test_offline_sync_idempotent_ops(self):
        s = self.sess()
        ops = [{"op_id": "op1", "kind": "task", "text": "offline task"},
               {"op_id": "op2", "kind": "note", "text": "offline note"},
               {"op_id": "op3", "kind": "support", "title": "Offline bug",
                "body": "reported while offline"}]
        r = app.offline_sync(s, "", ops)
        self.assertEqual([x["status"] for x in r["results"]], ["done"] * 3)
        r2 = app.offline_sync(s, "", ops)  # replay: no duplicates
        self.assertEqual([x["status"] for x in r2["results"]], ["duplicate"] * 3)
        st = app.personal_state(s)
        self.assertEqual(len([t for t in st["tasks"] if t["text"] == "offline task"]), 1)
        self.assertEqual(len(app.support_action("list", s, "", {})["tickets"]), 1)
    def test_offline_chat_op_executes_and_notifies(self):
        s = self.sess()
        r = app.offline_sync(s, "", [{"op_id": "c1", "kind": "chat",
                                      "text": "calculate 12*8"}])
        self.assertEqual(r["results"][0]["status"], "done")
        self.assertIn("96", r["results"][0]["reply"])
    def test_sw_and_ui_offline_support_surface(self):
        self.assertIn("devon-v68", app.SW_JS)
        self.assertIn("/api/offline", app.SW_JS)      # SW flushes via sync endpoint
        self.assertIn("offlineBrain", app.HTML)       # local deterministic brain
        self.assertIn("devon-state-cache", app.HTML)  # cached state for offline
        self.assertIn('data-page="support"', app.HTML)
        self.assertIn('id="page-support"', app.HTML)
        self.assertIn("/api/support", app.HTML)
        self.assertIn("support-screenshot", app.HTML)
if __name__ == "__main__":
    unittest.main()
