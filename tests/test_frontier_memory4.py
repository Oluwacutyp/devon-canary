"""frontier-memory4: orphan sweep + identity expiry/corroboration.

Generic mechanism, unseen values: temporary facts scoped to
deleted chats are swept (surviving/legacy/long-term kept);
identity fields carry expiry/thread scope/corroboration and
every consumer sees only active identity."""
import copy, os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime(2026, 12, 31, 9, 0)

def me_with(facts=None, identity=None, meta=None, chats=None):
    return {"identity": identity or {}, "identity_meta": meta or {},
            "identity_since": {}, "tasks": [], "reminders": [],
            "facts": copy.deepcopy(facts or []),
            "chats": chats if chats is not None else
                     [{"id": "chat-A"}, {"id": "chat-B"}]}

class FrontierMemory4(unittest.TestCase):
    def test_orphan_sweep_exactness(self):
        me = me_with([
            {"text": "orphan hint quokka", "source": "taught",
             "temporary": True, "thread_id": "chat-deleted"},
            {"text": "surviving hint mango", "source": "taught",
             "temporary": True, "thread_id": "chat-A"},
            {"text": "long term zebra", "source": "taught",
             "thread_id": "chat-deleted"},
            {"text": "legacy temporary", "source": "taught",
             "temporary": True}])
        purged = app.sweep_orphan_thread_facts(me)
        self.assertEqual(purged, ["orphan hint quokka"])
        self.assertEqual([app._fact_text(f) for f in me["facts"]],
                         ["surviving hint mango", "long term zebra",
                          "legacy temporary"])
        self.assertEqual(app.sweep_orphan_thread_facts(me), [])
        # unknown chat list sweeps nothing, never guesses
        me2 = me_with(me["facts"], chats=[])
        self.assertEqual(app.sweep_orphan_thread_facts(me2), [])
        self.assertEqual(len(me2["facts"]), 3)
        # explicit surviving set works even with no chats stored
        purged = app.sweep_orphan_thread_facts(me2, ["chat-B"])
        self.assertEqual(purged, ["surviving hint mango"])

    def test_identity_expiry_and_thread_scope(self):
        me = me_with(identity={"name": "Zed", "city": "Lagos",
                               "currency": "NGN"},
                     meta={"city": {"expires": "2026-01-01"},
                           "currency": {"temporary": True,
                                        "thread_id": "chat-A"}})
        prov = app.identity_provenance(me, now=NOW, thread_id="chat-B")
        self.assertEqual([r["field"] for r in prov["active"]], ["name"])
        reasons = {r["field"]: r["excluded_reason"]
                   for r in prov["inactive"]}
        self.assertEqual(reasons, {"city": "expired",
                                   "currency": "temporary"})
        self.assertEqual(app.active_identity(me, NOW, "chat-A"),
                         {"name": "Zed", "currency": "NGN"})
        surf = app._memory_surface(me, thread_id="chat-B")
        self.assertEqual([r["field"] for r in surf["identity"]],
                         ["name"])
        self.assertEqual(len(surf["inactive_identity"]), 2)
        text = app._memory_text(me, thread_id="chat-B")
        self.assertIn("[not used: expired] city: Lagos", text)
        self.assertIn("[not used: temporary] currency: NGN", text)
        # count excludes inactive identity
        self.assertEqual(app._memory_count(me, thread_id="chat-B"), 1)
        # greeting never uses an other-chat temporary name
        me2 = me_with(identity={"name": "Tempname"},
                      meta={"name": {"temporary": True,
                                     "thread_id": "chat-A"}})
        self.assertNotIn("Tempname", app._greeting_reply(me2))
        # expired timezone does not drive local time
        me3 = me_with(identity={"timezone": "Africa/Lagos"},
                      meta={"timezone": {"expires": "2020-01-01"}})
        _loc, tz = app._local_now(me3, "Europe/London")
        self.assertEqual(tz, "Europe/London")

    def test_identity_corroboration_decay(self):
        me = me_with(identity={"city": "Accra"},
                     meta={"city": {"corroborations": 3}})
        me["identity_since"] = {"city": "2026-12-01 09:00 UTC"}
        row = app.identity_provenance(me, now=NOW)["active"][0]
        self.assertGreater(row["confidence"], 0.95)
        self.assertEqual(row["corroborations"], 3)
        row = app.corroborate_identity(me, "my city", now=NOW)
        self.assertEqual(row["corroborations"], 4)
        row = app.corroborate_identity(me, "Accra", "contradict",
                                       now=NOW)
        self.assertEqual(row["contradictions"], 1)
        self.assertIsNone(app.corroborate_identity(me, "planet"))
        # old unconfirmed identity decays below fresh taught
        me_old = me_with(identity={"city": "Accra"})
        me_old["identity_since"] = {"city": "2020-01-01 09:00 UTC"}
        old = app.identity_provenance(me_old, now=NOW)["active"][0]
        self.assertLess(old["confidence"], 0.95)
        self.assertTrue(old["decayed"])

    def test_scoped_teach_and_duplicate_corroborates(self):
        me = me_with()
        r = app._learn_identity(me, "temporarily, my name is Zed",
                                thread_id="chat-A")
        self.assertEqual(r[0], "name")
        self.assertEqual(app.active_identity(me, thread_id="chat-A"),
                         {"name": "Zed"})
        self.assertEqual(app.active_identity(me, thread_id="chat-B"),
                         {})
        # duplicate teach corroborates, keeps scope
        app._learn_identity(me, "my name is Zed", thread_id="chat-A")
        meta = me["identity_meta"]["name"]
        self.assertEqual(meta["corroborations"], 1)
        self.assertTrue(meta["temporary"])
        # expiry teach
        app._learn_identity(me, "i live in Kumasi until 2027-06-01",
                            thread_id="chat-A")
        self.assertEqual(me["identity_meta"]["city"]["expires"],
                         "2027-06-01")
        self.assertEqual(
            app.active_identity(me, datetime(2027, 7, 1),
                                "chat-A").get("city"), None)
        # new value resets scope/counts
        app._learn_identity(me, "my name is Ama", thread_id="chat-B")
        self.assertEqual(app.active_identity(me, thread_id="chat-B")
                         ["name"], "Ama")
        self.assertEqual(me["identity_meta"]["name"]
                         ["corroborations"], 0)

    def test_chat_end_to_end_sweep_and_identity(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("my name is Zed for this chat only")[
            "state"]["session"]
        r = app.chat("what do you know about me", sid)["reply"]
        self.assertIn("Zed", r)
        st = app.chats_action("new", sid)
        other = st["active_chat"]
        r = app.chat("what do you know about me", sid,
                     chat_id=other)["reply"]
        self.assertIn("[not used: temporary] name: Zed", r)
        # confirm by field through chat directive
        r = app.chat("confirm that name", sid, chat_id=other)["reply"]
        self.assertIn("Confirmation recorded: name: Zed", r)
        # orphan fact planted for a deleted chat is swept on
        # the next chats_action, surfaced in state
        home = app.load_home()
        me = next(iter(home["scopes"].values()))
        me.setdefault("facts", []).append(
            {"text": "orphan dock hint", "source": "taught",
             "temporary": True, "thread_id": "chat-gone"})
        app.save_home(home)
        st = app.chats_action("select", sid, chat_id=other)
        self.assertEqual(st.get("orphan_purged_thread_facts"),
                         ["orphan dock hint"])

if __name__ == "__main__":
    unittest.main()
