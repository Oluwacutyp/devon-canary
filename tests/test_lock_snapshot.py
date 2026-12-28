import os
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app

_ORIG_GROQ = app.groq_chat
_ORIG_GW = app.brain_gateway


class LockSnapshot(unittest.TestCase):
    """Snapshot-compute-save: a slow brain job for one user must not
    stall other users (or reads), and concurrent same-home writes made
    while it computes must survive its save (three-way merge)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        app.brain_gateway = lambda: "http://gw"
        self.started = threading.Event()
        self.release = threading.Event()

        def slow_brain(me, msg, max_tokens=800):
            self.started.set()
            self.release.wait(10)
            return "Slow answer done."
        app.groq_chat = slow_brain
        self.addCleanup(self.release.set)

    def tearDown(self):
        app.groq_chat = _ORIG_GROQ
        app.brain_gateway = _ORIG_GW

    def guest(self):
        return app.personal_state("")["session"]

    def slow_chat(self, session, msg="tell me a long story about a river"):
        box = {}
        t = threading.Thread(
            target=lambda: box.update(out=app.chat(msg, session)),
            daemon=True)
        t.start()
        self.assertTrue(self.started.wait(5), "slow brain never started")
        return t, box

    def test_slow_user_does_not_stall_other_user_or_reads(self):
        a, b = self.guest(), self.guest()
        t, box = self.slow_chat(a)
        done = {}
        bt = threading.Thread(
            target=lambda: done.update(
                out=app.chat("add task: bee job", b),
                state=app.personal_state(b)),
            daemon=True)
        bt.start()
        bt.join(3)
        stalled = bt.is_alive()
        self.release.set()
        t.join(5); bt.join(5)
        self.assertFalse(stalled,
                         "other user stalled behind slow brain job")
        self.assertIn("bee job", done["out"]["reply"])
        self.assertEqual(box["out"]["reply"], "Slow answer done.")

    def test_concurrent_same_home_writes_survive_slow_save(self):
        a = self.guest()
        app.chat("remember that I like mango", a)
        t, _box = self.slow_chat(a)
        # Same home, while the slow job computes unlocked:
        app.chat("add task: concurrent task", a)
        app.chat("remember that I like plantain", a)
        app.chat("daily", a)
        self.release.set()
        t.join(5)
        st = app.personal_state(a)
        self.assertIn("concurrent task",
                      [x["text"] for x in st["tasks"]])
        self.assertIn("I like mango", st["facts"])
        self.assertIn("I like plantain", st["facts"])
        self.assertEqual(st["wallet"], 2500)  # daily is quest board now: no flat claim
        turns = [c["devon"] for c in st["chat"]]
        self.assertIn("Slow answer done.", turns)

    def test_forget_during_slow_job_is_not_resurrected(self):
        a = self.guest()
        app.chat("remember that my codeword is snowglobe", a)
        t, _box = self.slow_chat(a)
        app.chat("forget snowglobe", a)
        self.release.set()
        t.join(5)
        st = app.personal_state(a)
        self.assertNotIn("my codeword is snowglobe", st["facts"])
        self.assertNotIn("snowglobe", str(st["chat"]).lower()
                         .replace("forget request", ""))

    def test_fresh_home_concurrent_first_chats_both_survive(self):
        # No prior write: each concurrent snapshot seeds its own blank
        # thread; the slow save must not drop its turn/thread.
        a = self.guest()
        t, _box = self.slow_chat(a)
        app.chat("add task: first write", a)
        self.release.set()
        t.join(5)
        st = app.personal_state(a)
        self.assertIn("first write", [x["text"] for x in st["tasks"]])
        home = app.load_home()
        scope = next(k for k in home["scopes"]
                     if k.startswith("guest:"))
        turns = [c["devon"] for th in home["scopes"][scope]["chats"]
                 for c in th["messages"]]
        self.assertIn("Slow answer done.", turns)


if __name__ == "__main__":
    unittest.main()
