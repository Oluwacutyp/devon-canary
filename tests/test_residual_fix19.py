import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import app

class Fix19(unittest.TestCase):
    def setUp(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
    def test_day_organ_restored(self):
        sid = app.chat("remember that rent is the 1st")["state"]["session"]
        c = app.chat("no — rent is the 3rd, and never comment "
                     "without asking", sid)
        self.assertEqual(c["tool"], "memory.correct")
        self.assertFalse(any("rent is the 1st" in f
                             for f in c["state"]["facts"]))
        self.assertEqual(app.chat("comment on that issue", sid)["tool"],
                         "rules.blocked")
        w = app.chat("run my morning now", sid)
        self.assertEqual(w["tool"], "proactive.wake")
        self.assertEqual(w["state"]["today"]["proactive"]["wakes"], 1)
        p = app.chat("show proof", sid)
        self.assertEqual(p["tool"], "proof.drawer")
        self.assertTrue(p["state"]["proof"]["receipts"]["chain_valid"])
    def test_image_not_design_door(self):
        r = app.chat("generate image of a purple robot ninja")
        self.assertNotEqual(r["tool"], "design.refused-image")
    def test_tool_birth_own_scope(self):
        r = app.chat("birth a tool that flags stale repos")
        self.assertEqual(r["tool"], "tool.birth")
        self.assertEqual(r["state"]["tools"][0]["test"], "PASS")
        sid = r["state"]["session"]
        self.assertEqual(app.chat("undo tool", sid)["state"]["tools"], [])
    def test_deleted_home_not_resurrected_from_bak(self):
        app.chat("my name is Ada")
        app.chat("add task: x")
        os.remove(app.HOME_FILE)
        self.assertEqual(app.load_home().get("scopes"), {})

if __name__ == "__main__":
    unittest.main()
