"""frontier-memory5: identity contradiction supersedes.

Generic mechanism, unseen values: explicit contradiction removes
the field from identity (all consumers stop), tombstone/history
keep provenance, replacement statement supersedes in one step,
revival is explicit only, ambiguity changes nothing."""
import copy, os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime(2026, 12, 31, 9, 0)

def me_with(identity=None, meta=None, facts=None):
    return {"identity": identity or {}, "identity_meta": meta or {},
            "identity_since": {}, "fact_history": [], "tasks": [],
            "reminders": [], "facts": copy.deepcopy(facts or []),
            "chats": [{"id": "chat-A"}, {"id": "chat-B"}]}

class FrontierMemory5(unittest.TestCase):
    def test_contradict_field_supersedes_everywhere(self):
        me = me_with({"name": "Quokka", "city": "Lagos",
                      "timezone": "Africa/Lagos"})
        row = app.corroborate_identity(me, "my city", "contradict",
                                       now=NOW)
        self.assertTrue(row["superseded"])
        self.assertFalse(row["active"])
        self.assertEqual(row["excluded_reason"], "contradicted")
        self.assertNotIn("city", me["identity"])
        self.assertEqual(app.active_identity(me, NOW),
                         {"name": "Quokka",
                          "timezone": "Africa/Lagos"})
        prov = app.identity_provenance(me, now=NOW)
        self.assertEqual([r["field"] for r in prov["inactive"]],
                         ["city"])
        self.assertEqual(prov["counts"],
                         {"active": 2, "inactive": 1})
        surf = app._memory_surface(me)
        self.assertEqual([r["field"] for r in surf["identity"]],
                         ["name", "timezone"])
        self.assertIn("[not used: contradicted] city: Lagos",
                      app._memory_text(me))
        self.assertEqual(me["fact_history"][-1]["was"], "Lagos")
        self.assertEqual(me["fact_history"][-1]["reason"],
                         "contradicted")
        brief = app.frontier_brief(me, now=NOW)
        self.assertIn({"field": "city", "reason": "contradicted"},
                      brief["identity_inactive"])
        # re-contradiction idempotent, no double history
        n = len(me["fact_history"])
        row2 = app.corroborate_identity(me, "Lagos", "contradict",
                                        now=NOW)
        self.assertTrue(row2["superseded"])
        self.assertEqual(len(me["fact_history"]), n)
        self.assertEqual(row2["contradictions"], 1)

    def test_contradicted_name_timezone_not_used(self):
        me = me_with({"name": "Tempname",
                      "timezone": "Africa/Lagos"})
        app.corroborate_identity(me, "name", "contradict", now=NOW)
        self.assertNotIn("Tempname", app._greeting_reply(me))
        app.corroborate_identity(me, "Africa/Lagos", "contradict",
                                 now=NOW)
        _loc, tz = app._local_now(me, "Europe/London")
        self.assertEqual(tz, "Europe/London")
        why = app._why_used_text(me, "name")
        self.assertTrue(any("do NOT use it (contradicted)" in w
                            for w in why), why)

    def test_replacement_statement_supersedes(self):
        me = me_with({"city": "Lagos"})
        row = app.corroborate_identity(
            me, "my city is Abuja", "contradict", now=NOW)
        self.assertTrue(row["replaced"])
        self.assertEqual(row["superseded_from"], "Lagos")
        self.assertEqual(me["identity"]["city"], "Abuja")
        self.assertTrue(row["active"])
        self.assertEqual(me["fact_history"][-1]["was"], "Lagos")
        self.assertEqual(me["fact_history"][-1]["now"], "Abuja")
        # stating the stored value under contradiction removes it
        row = app.corroborate_identity(
            me, "my city is Abuja", "contradict", now=NOW)
        self.assertTrue(row["superseded"])
        self.assertNotIn("city", me["identity"])
        # replacement after tombstone revives with history
        row = app.corroborate_identity(
            me, "my city is Kano", "contradict", now=NOW)
        self.assertEqual(me["identity"]["city"], "Kano")
        self.assertEqual(row["superseded_from"], "Abuja")
        # nothing stored: contradiction teaches nothing
        me2 = me_with()
        self.assertIsNone(app.corroborate_identity(
            me2, "my city is Abuja", "contradict", now=NOW))
        self.assertEqual(me2["identity"], {})

    def test_revival_explicit_only(self):
        me = me_with({"name": "Quokka"})
        app.corroborate_identity(me, "name", "contradict", now=NOW)
        self.assertEqual(app.active_identity(me, NOW), {})
        row = app.corroborate_identity(me, "name", "confirm",
                                       now=NOW)
        self.assertTrue(row["revived"])
        self.assertEqual(me["identity"]["name"], "Quokka")
        # contradict again, re-teach same value revives active
        app.corroborate_identity(me, "Quokka", "contradict",
                                 now=NOW)
        self.assertNotIn("name", me["identity"])
        app._learn_identity(me, "my name is Quokka")
        self.assertEqual(app.active_identity(me, NOW),
                         {"name": "Quokka"})
        prov = app.identity_provenance(me, now=NOW)
        self.assertEqual(prov["counts"]["inactive"], 0)
        # contradict, teach new value: history was->now kept
        app.corroborate_identity(me, "name", "contradict", now=NOW)
        app._learn_identity(me, "my name is Zebra")
        self.assertEqual(me["identity"]["name"], "Zebra")
        self.assertEqual(me["fact_history"][-1]["was"], "Quokka")
        self.assertEqual(me["fact_history"][-1]["now"], "Zebra")

    def test_ambiguity_and_unknown_change_nothing(self):
        me = me_with({"city": "Springfield",
                      "state": "Springfield"})
        self.assertIsNone(app.corroborate_identity(
            me, "Springfield", "contradict", now=NOW))
        self.assertEqual(me["identity"],
                         {"city": "Springfield",
                          "state": "Springfield"})
        self.assertIsNone(app.corroborate_identity(
            me, "planet", "contradict", now=NOW))
        # confirm differing statement is not a teach
        me2 = me_with({"city": "Lagos"})
        self.assertIsNone(app.corroborate_identity(
            me2, "my city is Abuja", "confirm", now=NOW))
        self.assertEqual(me2["identity"]["city"], "Lagos")
        row = app.corroborate_identity(
            me2, "my city is Lagos", "confirm", now=NOW)
        self.assertEqual(row["corroborations"], 1)

    def test_end_to_end_chat(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("i live in Lagos")["state"]["session"]
        r = app.chat("that's wrong: my city is Abuja", sid)["reply"]
        self.assertIn("Superseded Lagos", r)
        r = app.chat("who am i", sid)["reply"]
        self.assertIn("city: Abuja", r.split("Changed:")[0])
        self.assertNotIn("city: Lagos", r.split("Changed:")[0])
        r = app.chat("that's wrong: city", sid)["reply"]
        self.assertIn("Superseded — no longer used", r)
        r = app.chat("who am i", sid)["reply"]
        self.assertNotIn("Abuja", r.split("Changed:")[0])
        r = app.chat("confirm that city", sid)["reply"]
        self.assertIn("Revived", r)
        r = app.chat("who am i", sid)["reply"]
        self.assertIn("city: Abuja", r)

if __name__ == "__main__":
    unittest.main()
