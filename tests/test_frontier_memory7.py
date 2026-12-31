"""frontier-memory7: settings/profile write after a tombstone.

Generic mechanism, unseen values: a Settings profile write after
contradicting a field must not inherit the tombstone's stale
contradiction count / superseded flag / expiry / thread scope;
routine re-save of the same active value leaves meta untouched;
clearing behaves honestly both ways."""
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

def active_row(me, field):
    rows = [r for r in app.identity_provenance(me, now=NOW)["active"]
            if r["field"] == field]
    return rows[0] if rows else None

class FrontierMemory7(unittest.TestCase):
    def test_settings_write_after_tombstone_fresh_confidence(self):
        me = me_with(identity={"city": "Lagos"})
        app.corroborate_identity(me, "city", "contradict", now=NOW)
        self.assertEqual(me["identity_meta"]["city"]["contradictions"], 1)
        was = app._profile_identity_write(me, "city", "Abuja", "settings")
        self.assertEqual(was, "Lagos")
        row = active_row(me, "city")
        self.assertEqual(row["value"], "Abuja")
        self.assertEqual(row["contradictions"], 0)
        self.assertGreater(row["confidence"], 0.9)
        self.assertEqual(row["confidence_band"], "high")
        self.assertEqual(row["source"], "taught")
        self.assertEqual(me["identity_meta"]["city"]["via"], "settings")
        self.assertFalse(me["identity_meta"]["city"]["superseded"])
        self.assertEqual(me["identity_meta"]["city"]["superseded_from"],
                         "Lagos")
        self.assertEqual(app.active_identity(me, NOW)["city"], "Abuja")
        hist = me["fact_history"][-1]
        self.assertEqual((hist["was"], hist["now"], hist["reason"]),
                         ("Lagos", "Abuja", "contradicted"))
        # no inactive tombstone row remains for the field
        self.assertEqual(app.identity_provenance(me, now=NOW)["counts"],
                         {"active": 1, "inactive": 0})

    def test_settings_rewrite_same_tombstoned_value_revives_fresh(self):
        me = me_with(meta={"name": {
            "superseded": True, "superseded_value": "Quokka",
            "superseded_at": "2026-12-31 09:00 UTC",
            "contradictions": 3, "expires": "2020-01-01",
            "temporary": True, "thread_id": "chat-B"}})
        app._profile_identity_write(me, "name", "Quokka", "settings")
        row = active_row(me, "name")
        self.assertIsNotNone(row)  # not expired / other-chat scoped
        self.assertEqual(row["contradictions"], 0)
        self.assertFalse(row["temporary"])
        self.assertIsNone(row["expires"])
        self.assertEqual(me["fact_history"][-1]["reason"], "revived")

    def test_routine_resave_same_value_keeps_meta(self):
        meta = {"city": {"source": "taught", "expires": None,
                         "temporary": True, "thread_id": "chat-A",
                         "corroborations": 2, "contradictions": 1}}
        me = me_with(identity={"city": "Lagos"}, meta=copy.deepcopy(meta))
        app._profile_identity_write(me, "city", "Lagos", "settings")
        self.assertEqual(me["identity_meta"], meta)
        self.assertEqual(me["fact_history"], [])

    def test_changed_value_resets_counts_and_scope(self):
        me = me_with(identity={"city": "Lagos"}, meta={"city": {
            "source": "taught", "expires": "2027-01-01",
            "temporary": True, "thread_id": "chat-A",
            "corroborations": 5, "contradictions": 2}})
        app._profile_identity_write(me, "city", "Accra", "settings")
        row = active_row(me, "city")
        self.assertEqual((row["corroborations"], row["contradictions"]),
                         (0, 0))
        self.assertFalse(row["temporary"])
        self.assertEqual(me["fact_history"][-1]["was"], "Lagos")

    def test_clear_stored_then_rewrite_fresh_clear_absent_keeps_tomb(self):
        me = me_with(identity={"city": "Lagos"},
                     meta={"city": {"contradictions": 4,
                                    "corroborations": 1}})
        me["identity_since"]["city"] = "2026-01-01 09:00 UTC"
        app._profile_identity_write(me, "city", "", "settings")
        self.assertNotIn("city", me["identity"])
        self.assertNotIn("city", me["identity_meta"])
        self.assertNotIn("city", me["identity_since"])
        app._profile_identity_write(me, "city", "Kano", "settings")
        self.assertEqual(active_row(me, "city")["contradictions"], 0)
        # clearing an absent tombstoned field is a no-op
        me2 = me_with(meta={"city": {
            "superseded": True, "superseded_value": "Lagos",
            "contradictions": 1}})
        app._profile_identity_write(me2, "city", "", "settings")
        self.assertTrue(me2["identity_meta"]["city"]["superseded"])
        self.assertEqual(me2["fact_history"], [])

    def test_stale_meta_absent_field_and_forged_shapes(self):
        me = me_with(meta={"city": {"contradictions": 9,
                                    "expires": "2020-01-01"}})
        app._profile_identity_write(me, "city", "Jos", "settings")
        self.assertEqual(active_row(me, "city")["contradictions"], 0)
        me2 = me_with(identity={"city": "Lagos"}, meta="forged")
        app._profile_identity_write(me2, "city", "Jos", "settings")
        self.assertEqual(active_row(me2, "city")["value"], "Jos")
        me3 = {"identity": "forged", "identity_meta": {"city": "x"},
               "fact_history": "forged"}
        app._profile_identity_write(me3, "city", "Jos", "settings")
        self.assertEqual(me3["identity"]["city"], "Jos")
        self.assertEqual(me3["identity_meta"]["city"]["contradictions"], 0)
        # other fields untouched
        me4 = me_with(identity={"name": "Quokka", "city": "Lagos"},
                      meta={"name": {"corroborations": 3,
                                     "contradictions": 0}})
        app._profile_identity_write(me4, "city", "Abuja", "settings")
        self.assertEqual(me4["identity_meta"]["name"]["corroborations"], 3)

    def test_settings_action_end_to_end(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("my name is Quokka")["state"]["session"]
        r = app.chat("that's wrong: my name is Quokka", sid)["reply"]
        self.assertIn("Superseded", r)
        st = app.settings_action("update", sid,
                                 profile={"name": "Zebra"})
        self.assertEqual(st["identity"]["name"], "Zebra")
        # routine re-save with same profile keeps it active
        st = app.settings_action("update", sid,
                                 profile={"name": "Zebra", "city": ""})
        self.assertEqual(st["identity"]["name"], "Zebra")
        r = app.chat("what do you remember about me", sid)["reply"]
        self.assertIn("Zebra", r)
        self.assertNotIn("[not used: contradicted] name", r)

    def test_correction_path_after_tombstone(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("i live in Lagos")["state"]["session"]
        app.chat("that's wrong: city", sid)
        r = app.chat("actually my city is Abuja", sid)["reply"]
        self.assertIn("Abuja", r)
        r = app.chat("what do you remember about me", sid)["reply"]
        self.assertIn("Abuja", r)
        self.assertNotIn("[not used: contradicted] city", r)

if __name__ == "__main__":
    unittest.main()
