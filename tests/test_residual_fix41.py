import json, os, sys, tempfile, threading, unittest
os.environ.setdefault("DEVON_MOCK", "1")
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix=".json"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app, avatar

class Fix41(unittest.TestCase):
    def test_avatar_clean_neighbour_kept_secret_redacted(self):
        q = avatar.audience_queue([
            {"user": "a", "text": "hi!", "priority": 1},
            {"user": "a", "text": "hi!"},
            {"user": "b", "text": "password: hunter2 https://spam.example",
             "priority": 9},
            {"user": "a", "text": "again"}, {"user": "a", "text": "third"},
        ], limit=5)
        self.assertEqual(q["queue"][0]["user"], "a")
        self.assertEqual(q["queue"][0]["text"], "hi!")
        self.assertNotIn("hunter2", json.dumps(q))
        self.assertNotIn("spam.example", json.dumps(q))
        self.assertGreaterEqual(q["dropped"], 2)  # dupe + per-user cap
    def test_avatar_unknown_clean_neighbour_kept(self):
        q = avatar.audience_queue([
            {"user": "alice", "text": "great stream"},
            {"user": "bob", "text": "password: hunter2"},
            {"user": "carol", "text": "welcome everyone"},
        ], limit=5)
        users = [r["user"] for r in q["queue"]]
        self.assertIn("alice", users)
        self.assertIn("carol", users)
        self.assertNotIn("hunter2", json.dumps(q))
    def test_avatar_split_secret_value_still_redacted(self):
        q = avatar.audience_queue([
            {"user": "a", "text": "my password is"},
            {"user": "b", "text": "hunter2secret"},
        ], limit=5)
        self.assertNotIn("hunter2secret", json.dumps(q))
    def test_rig_legit_exact_only_tail_refused(self):
        parts = list(avatar.PARTS)
        self.assertEqual(
            avatar.rig_plan("secret-garden.png", parts, 100, 100)["image"],
            "secret-garden.png")
        self.assertEqual(
            avatar.rig_plan("private-school.png", parts, 100, 100)["image"],
            "private-school.png")
        with self.assertRaises(ValueError):
            avatar.rig_plan("secret-garden-rose.png", parts, 100, 100)
    def test_fresh_home_concurrent_first_chats_both_survive(self):
        tmp = tempfile.mkdtemp()
        old_home, old_groq, old_gw = app.HOME_FILE, app.groq_chat, app.brain_gateway
        app.HOME_FILE = os.path.join(tmp, "home.json")
        app.brain_gateway = lambda: "http://gw"
        started, release = threading.Event(), threading.Event()
        def slow(me, msg, max_tokens=800, **_kw):  # fix109: groq_chat gained stream_tokens kwarg
            started.set(); release.wait(10); return "Slow answer done."
        app.groq_chat = slow
        try:
            a = app.personal_state("")["session"]
            box = {}
            t = threading.Thread(
                target=lambda: box.update(
                    out=app.chat("tell me a long story about a river", a)),
                daemon=True)
            t.start()
            self.assertTrue(started.wait(5))
            app.chat("add task: first write", a)
            release.set(); t.join(5)
            st = app.personal_state(a)
            self.assertIn("first write", [x["text"] for x in st["tasks"]])
            home = app.load_home()
            scope = next(k for k in home["scopes"] if k.startswith("guest:"))
            turns = [c["devon"] for th in home["scopes"][scope]["chats"]
                     for c in th["messages"]]
            self.assertIn("Slow answer done.", turns)
        finally:
            release.set()
            app.HOME_FILE, app.groq_chat, app.brain_gateway = \
                old_home, old_groq, old_gw
    def test_delete_chat_mid_reply_still_not_resurrected(self):
        base = app._blank()
        cid = base["chats"][0]["id"]
        new = app._plain_copy(base)
        new["chats"][0]["messages"].append(
            {"you": "hi", "devon": "hello", "ts": app._stamp()})
        cur = app._plain_copy(base)
        cur["chats"] = [{"id": "chat-other", "title": "Other",
                         "messages": [], "created": app._stamp(),
                         "updated": app._stamp()}]
        cur["active_chat"] = "chat-other"
        merged = app._merge3(base, new, cur)
        self.assertNotIn(cid, [c["id"] for c in merged["chats"]])

if __name__ == "__main__":
    unittest.main()
