import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class BreakerAudit2(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        app.OWNER_KEY = "owner-test-key"
        self.s = app.personal_state("")["session"]

    def test_browser_guard_hostname_no_nameerror(self):
        # public hostname passes guard (no fetch); private decimal IP refused
        orig = app._socket.getaddrinfo
        app._socket.getaddrinfo = lambda h, p: [(2, 1, 6, "", ("93.184.216.34", 0))]
        try:
            self.assertEqual(app._browser_guard("https://example.com/"),
                             "https://example.com/")
        finally:
            app._socket.getaddrinfo = orig
        with self.assertRaises(ValueError):
            app._browser_guard("http://2130706433/")
        with self.assertRaises(ValueError):
            app._browser_guard("https://example.com:22/")
        with self.assertRaises(ValueError):
            app._browser_guard("http://127.0.0.1/")

    def test_offline_malformed_ops_named_not_silent(self):
        with self.assertRaises(ValueError):
            app.offline_sync(self.s, "", "hello")
        with self.assertRaises(ValueError):
            app.offline_sync(self.s, "", {"a": 1})
        r = app.offline_sync(self.s, "", ["junk", {"op_id": "o1", "kind": "task", "text": "t1"}])
        self.assertEqual(r["results"][0]["status"], "failed")
        self.assertEqual(r["results"][1]["status"], "done")

    def test_slots_negative_bet_refused_no_debit(self):
        before = app.personal_state(self.s)["wallet"]
        r = app.chat("slots -100", self.s, "")
        self.assertIn("negative", r["reply"].lower())
        self.assertEqual(app.personal_state(self.s)["wallet"], before)

    def test_auth_nonstring_credentials_refused(self):
        with self.assertRaises(ValueError):
            app.auth_action("register", 12345, "password123", self.s)
        with self.assertRaises(ValueError):
            app.auth_action("register", "goodname", 12345678, self.s)

    def test_two_user_isolation_artifacts_tasks_search(self):
        s2 = app.personal_state("")["session"]
        app.artifacts_action("create", self.s, "", "", "secret", "topsecret-content")
        app.tasks_action("add", self.s, "", -1, "s1onlytask")
        self.assertEqual(app.search_all(s2, "", "topsecret")["hits"], [])
        self.assertEqual(app.personal_state(s2)["tasks"], [])
        aid = app.personal_state(self.s)["artifacts"][-1]["id"]
        with self.assertRaises(ValueError):
            app.artifacts_action("delete", s2, "", aid)

if __name__ == "__main__":
    unittest.main()
