"""frontier-memory6: fact contradiction supersedes + derived identity.

Generic mechanism, unseen values: contradicting a fact makes it
inactive everywhere (recall/brain/brief/count/derived identity),
history keeps provenance, confirm revives explicitly, identity
and fact contradiction cross over, derived identity surfaces."""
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

class FrontierMemory6(unittest.TestCase):
    def test_fact_contradiction_supersedes_everywhere(self):
        me = me_with([
            {"text": "quokka vet is on Tuesdays", "source": "taught",
             "t": "2026-12-01 09:00 UTC"},
            {"text": "zebra dentist is on Fridays", "source": "taught",
             "t": "2026-12-01 09:00 UTC"}])
        row = app.corroborate_fact(
            me, "quokka vet is on Tuesdays", "contradict", now=NOW)
        self.assertTrue(row["superseded"])
        self.assertFalse(row["active"])
        self.assertEqual(row["excluded_reason"], "contradicted")
        self.assertEqual(row["contradictions"], 1)
        prov = app.memory_provenance(me, now=NOW)
        self.assertEqual([r["text"] for r in prov["active"]],
                         ["zebra dentist is on Fridays"])
        self.assertEqual([r["text"] for r in prov["inactive"]],
                         ["quokka vet is on Tuesdays"])
        ctx = app.memory_context(me, now=NOW)
        self.assertNotIn("quokka", str(ctx["facts"]))
        self.assertEqual(app._memory_count(me), 1)
        self.assertIn("[not used: contradicted] quokka vet",
                      app._memory_text(me))
        why = app._why_used_text(me, "quokka")
        self.assertTrue(any("do NOT use it (contradicted" in w
                            for w in why), why)
        self.assertEqual(me["fact_history"][-1]["reason"],
                         "contradicted")
        brief = app.frontier_brief(me, now=NOW)
        self.assertNotIn("quokka", str(brief.get("memory_low_confidence")))
        # idempotent re-contradiction
        n = len(me["fact_history"])
        row2 = app.corroborate_fact(
            me, "quokka vet is on Tuesdays", "contradict", now=NOW)
        self.assertTrue(row2["superseded"])
        self.assertEqual(row2["contradictions"], 1)
        self.assertEqual(len(me["fact_history"]), n)
        # explicit confirm revives
        row3 = app.corroborate_fact(
            me, "quokka vet is on Tuesdays", "confirm", now=NOW)
        self.assertTrue(row3["revived"])
        self.assertTrue(row3["active"])
        self.assertEqual(app._memory_count(me), 2)

    def test_ambiguous_unknown_change_nothing(self):
        me = me_with([
            {"text": "hint alpha mango", "source": "taught"},
            {"text": "hint beta mango", "source": "taught"}])
        self.assertIsNone(app.corroborate_fact(
            me, "mango", "contradict", now=NOW))
        self.assertIsNone(app.corroborate_fact(
            me, "no such fact", "contradict", now=NOW))
        self.assertTrue(all(app._fact_active(f) for f in me["facts"]))
        self.assertEqual(me["fact_history"], [])

    def test_derived_identity_from_fact_and_blocked(self):
        me = me_with([{"text": "i live in Lagos", "source": "taught",
                       "t": "2026-12-01 09:00 UTC"}])
        self.assertEqual(app._facts17(me).get("timezone"),
                         "Africa/Lagos")
        prov = app.identity_provenance(me, now=NOW)
        derived = [r for r in prov["active"] if r.get("derived")]
        self.assertEqual([(r["field"], r["source"]) for r in derived],
                         [("timezone", "derived")])
        self.assertEqual(app.active_identity(me, NOW)["timezone"],
                         "Africa/Lagos")
        why = app._why_used_text(me, "timezone")
        self.assertTrue(any("derived from a stored fact" in w
                            for w in why), why)
        # contradicting the fact kills derived timezone too
        app.corroborate_fact(me, "i live in Lagos", "contradict",
                             now=NOW)
        self.assertNotIn("timezone", app._facts17(me))
        self.assertNotIn("timezone", app.active_identity(me, NOW))
        _loc, tz = app._local_now(me, "Europe/London")
        self.assertEqual(tz, "Europe/London")

    def test_identity_contradiction_crosses_to_fact(self):
        me = me_with(
            facts=[{"text": "i live in Lagos", "source": "taught",
                    "t": "2026-12-01 09:00 UTC"}],
            identity={"city": "Lagos"})
        row = app.corroborate_identity(me, "city", "contradict",
                                       now=NOW)
        self.assertTrue(row["superseded"])
        self.assertTrue(me["facts"][0]["superseded"])
        self.assertNotIn("timezone", app._facts17(me))
        self.assertEqual(app.memory_provenance(me, now=NOW)["counts"],
                         {"active": 0, "inactive": 1})
        # confirm identity revives matching fact
        row = app.corroborate_identity(me, "city", "confirm",
                                       now=NOW)
        self.assertTrue(row["revived"])
        self.assertFalse(me["facts"][0]["superseded"])
        self.assertEqual(app._facts17(me).get("timezone"),
                         "Africa/Lagos")

    def test_fact_contradiction_crosses_to_identity(self):
        me = me_with(
            facts=[{"text": "my name is Quokka", "source": "taught",
                    "t": "2026-12-01 09:00 UTC"}],
            identity={"name": "Quokka"})
        app.corroborate_fact(me, "my name is Quokka", "contradict",
                             now=NOW)
        self.assertNotIn("name", me["identity"])
        self.assertNotIn("Quokka", app._greeting_reply(me))
        self.assertNotIn("name", app._facts17(me))
        # confirm fact revives identity tombstone
        app.corroborate_fact(me, "my name is Quokka", "confirm",
                             now=NOW)
        self.assertEqual(me["identity"]["name"], "Quokka")

    def test_tombstone_blocks_derived_reteach_reearns(self):
        me = me_with(
            facts=[{"text": "my timezone is Africa/Lagos",
                    "source": "taught",
                    "t": "2026-12-01 09:00 UTC"}],
            identity={"timezone": "Africa/Lagos"})
        app.corroborate_identity(me, "timezone", "contradict",
                                 now=NOW)
        self.assertNotIn("timezone", app._facts17(me))
        # a different derived value is not blocked
        me["facts"].append({"text": "i live in Accra",
                            "source": "taught",
                            "t": "2026-12-02 09:00 UTC"})
        self.assertEqual(app._facts17(me).get("timezone"),
                         "Africa/Accra")
        # explicit re-teach of tombstoned value after tombstone
        me2 = me_with(
            facts=[{"text": "my timezone is Africa/Lagos",
                    "source": "taught",
                    "t": "2027-01-05 09:00 UTC"}],
            meta={"timezone": {
                "superseded": True,
                "superseded_value": "Africa/Lagos",
                "superseded_at": "2026-12-31 09:00 UTC",
                "contradictions": 1}})
        self.assertEqual(app._facts17(me2).get("timezone"),
                         "Africa/Lagos")
        # expired/temporary facts derive nothing
        me3 = me_with([
            {"text": "i live in Lagos", "source": "taught",
             "expires": "2020-01-01"},
            {"text": "my name is Tempname", "source": "taught",
             "temporary": True, "thread_id": "chat-A"}])
        self.assertEqual(app._facts17(me3), {})

    def test_end_to_end_chat(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("remember that quokka vet is on Tuesdays")[
            "state"]["session"]
        r = app.chat("that's wrong: quokka vet is on Tuesdays",
                     sid)["reply"]
        self.assertIn("Contradiction recorded", r)
        self.assertIn("Superseded", r)
        r = app.chat("what do you remember about me", sid)["reply"]
        self.assertIn("[not used: contradicted] quokka vet", r)
        r = app.chat("confirm that quokka vet is on Tuesdays",
                     sid)["reply"]
        self.assertIn("Revived", r)

if __name__ == "__main__":
    unittest.main()
