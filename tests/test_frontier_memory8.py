"""frontier-memory8: re-remember revives the superseded row.

Generic mechanism, unseen values: re-remembering a contradicted
fact revives its tombstoned row in place (one row, fresh taught
meta, provenance kept) instead of appending a duplicate active
copy; exact duplicates from the old bug collapse; expired and
other-thread-temporary rows revive/promote in place; identity
statement revival crosses to the identity tombstone."""
import copy, os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime(2026, 12, 31, 9, 0)

def me_with(facts=None, identity=None, meta=None):
    return {"identity": identity or {}, "identity_meta": meta or {},
            "identity_since": {}, "fact_history": [], "tasks": [],
            "reminders": [], "facts": copy.deepcopy(facts or []),
            "chats": [{"id": "chat-A"}, {"id": "chat-B"}]}

class FrontierMemory8(unittest.TestCase):
    def test_re_remember_superseded_revives_row(self):
        me = me_with([{"text": "quokka vet is on Tuesdays",
                       "source": "taught", "confidence": 0.95,
                       "t": "2026-12-01 09:00 UTC"}])
        app.corroborate_fact(me, "quokka vet is on Tuesdays",
                             "contradict", now=NOW)
        self.assertEqual(app.memory_provenance(me, now=NOW)["counts"],
                         {"active": 0, "inactive": 1})
        row = app.remember_fact(me, "quokka vet is on Tuesdays",
                                now=NOW)
        self.assertTrue(row["revived"])
        self.assertTrue(row["active"])
        self.assertEqual(len(me["facts"]), 1)  # no duplicate copy
        self.assertFalse(me["facts"][0]["superseded"])
        self.assertEqual(row["contradictions"], 0)  # fresh taught
        self.assertEqual(row["confidence_band"], "high")
        self.assertEqual(app.memory_provenance(me, now=NOW)["counts"],
                         {"active": 1, "inactive": 0})
        self.assertEqual(me["fact_history"][-1]["reason"], "revived")
        self.assertEqual(me["facts"][0]["revived_from"],
                         "contradicted")
        # again: plain corroboration, still one row
        row2 = app.remember_fact(me, "Quokka vet is on Tuesdays.",
                                 now=NOW)
        self.assertTrue(row2["corroborated"])
        self.assertEqual(len(me["facts"]), 1)
        self.assertEqual(row2["corroborations"], 2)

    def test_old_bug_duplicates_collapse(self):
        # dead + active pair left by the old append path
        me = me_with([
            {"text": "zebra dentist is on Fridays",
             "source": "taught", "confidence": 0.95,
             "superseded": True, "contradictions": 1,
             "corroborations": 3, "t": "2026-12-01 09:00 UTC"},
            {"text": "zebra dentist is on Fridays",
             "source": "taught", "confidence": 0.95,
             "corroborations": 1, "t": "2026-12-02 09:00 UTC"}])
        row = app.remember_fact(me, "zebra dentist is on Fridays",
                                now=NOW)
        self.assertEqual(len(me["facts"]), 1)
        self.assertTrue(row["active"])
        self.assertEqual(row["collapsed"], 1)
        # counts merged by max + this corroboration, never summed
        self.assertEqual(row["corroborations"], 4)
        self.assertEqual(app.memory_provenance(me, now=NOW)["counts"],
                         {"active": 1, "inactive": 0})

    def test_expired_and_temporary_revive_in_place(self):
        me = me_with([
            {"text": "mango stall opens at dawn", "source": "taught",
             "expires": "2020-01-01", "t": "2019-12-01 09:00 UTC"},
            {"text": "harbour ferry code is blue", "source": "taught",
             "temporary": True, "thread_id": "chat-B",
             "t": "2026-12-01 09:00 UTC"}])
        row = app.remember_fact(me, "mango stall opens at dawn",
                                now=NOW)
        self.assertTrue(row["revived"])
        self.assertTrue(row["active"])
        self.assertIsNone(row["expires"])  # stale expiry dropped
        row = app.remember_fact(me, "harbour ferry code is blue",
                                thread_id="chat-A", now=NOW)
        self.assertTrue(row["revived"])
        self.assertTrue(row["active"])  # promoted long-term
        self.assertEqual(row["scope"], "long-term")
        self.assertEqual(len(me["facts"]), 2)
        # re-remember with a scope keeps that scope on revival
        app.corroborate_fact(me, "mango stall opens at dawn",
                             "contradict", now=NOW)
        row = app.remember_fact(
            me, "mango stall opens at dawn until 2027-06-01",
            now=NOW)
        self.assertTrue(row["revived"])
        self.assertEqual(row["expires"], "2027-06-01")
        self.assertEqual(len(me["facts"]), 2)

    def test_identity_statement_cross_revive(self):
        me = me_with(
            facts=[{"text": "i live in Lagos", "source": "taught",
                    "t": "2026-12-01 09:00 UTC"}],
            identity={"city": "Lagos"})
        app.corroborate_identity(me, "city", "contradict", now=NOW)
        self.assertNotIn("city", me["identity"])
        self.assertTrue(me["facts"][0]["superseded"])
        row = app.remember_fact(me, "i live in Lagos", now=NOW)
        self.assertTrue(row["revived"])
        self.assertEqual(len(me["facts"]), 1)
        self.assertEqual(me["identity"].get("city"), "Lagos")
        self.assertEqual(app._facts17(me).get("timezone"),
                         "Africa/Lagos")

    def test_create_and_legacy_and_forged(self):
        me = me_with(["legacy bare fact"])
        row = app.remember_fact(me, "legacy bare fact", now=NOW)
        self.assertTrue(row["corroborated"])
        self.assertEqual(len(me["facts"]), 1)
        self.assertIsInstance(me["facts"][0], dict)
        row = app.remember_fact(me, "brand new unseen fact", now=NOW)
        self.assertTrue(row["created"])
        self.assertEqual(len(me["facts"]), 2)
        # forged superseded shapes: only true-ish supersedes
        me2 = me_with([{"text": "forged shape fact",
                        "source": "taught", "superseded": "false"}])
        row = app.remember_fact(me2, "forged shape fact", now=NOW)
        self.assertTrue(row["corroborated"])
        self.assertEqual(len(me2["facts"]), 1)
        # sanitize survival of the revived row
        me3 = me_with([{"text": "quokka vet is on Tuesdays",
                        "source": "taught", "superseded": True,
                        "contradictions": 1}])
        app.remember_fact(me3, "quokka vet is on Tuesdays", now=NOW)
        clean = app._sanitize_me(me3)
        self.assertFalse(clean["facts"][0]["superseded"])

    def test_end_to_end_chat_and_memory_action(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("remember that quokka vet is on Tuesdays")[
            "state"]["session"]
        app.chat("that's wrong: quokka vet is on Tuesdays", sid)
        r = app.chat("remember that quokka vet is on Tuesdays",
                     sid)["reply"]
        self.assertIn("Revived", r)
        r = app.chat("what do you remember about me", sid)["reply"]
        self.assertNotIn("[not used: contradicted] quokka", r)
        # memory_action add_fact door: no duplicate either
        app.memory_action("add_fact", session=sid,
                          text="quokka vet is on Tuesdays")
        home = app.load_home()
        me = app._me_of(home, app.scope_of(sid, "")[0])
        texts = [app._fact_text(f) for f in me["facts"]]
        self.assertEqual(
            texts.count("quokka vet is on Tuesdays"), 1)

if __name__ == "__main__":
    unittest.main()
