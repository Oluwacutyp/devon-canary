"""frontier-memory9: correction + import through revive door.

Generic mechanism, unseen values: correcting back to a
superseded text revives its row in place (no duplicate);
importing an active copy revives a superseded local row,
re-import is idempotent, imported tombstones never kill
active local rows."""
import copy, os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime(2026, 12, 31, 9, 0)

def me_with(facts=None):
    return {"identity": {}, "identity_meta": {}, "identity_since": {},
            "fact_history": [], "tasks": [], "reminders": [],
            "facts": copy.deepcopy(facts or []),
            "chats": [{"id": "chat-A"}, {"id": "chat-B"}]}

def texts(me):
    return [app._fact_text(f) for f in me["facts"]]

class FrontierMemory9(unittest.TestCase):
    def test_import_active_revives_superseded_local(self):
        me = me_with([{"text": "quokka vet is on Tuesdays",
                       "source": "taught", "confidence": 0.95,
                       "superseded": True, "contradictions": 1,
                       "t": "2026-12-01 09:00 UTC"}])
        stats = app._import_facts_revive(me, [
            {"text": "quokka vet is on Tuesdays", "source": "taught",
             "confidence": 0.95, "corroborations": 2,
             "t": "2026-12-02 09:00 UTC"}])
        self.assertEqual(stats["revived"], 1)
        self.assertEqual(len(me["facts"]), 1)
        self.assertFalse(me["facts"][0]["superseded"])
        self.assertEqual(me["facts"][0]["source"], "import")
        self.assertEqual(me["facts"][0]["contradictions"], 0)
        self.assertEqual(
            app.memory_provenance(me, now=NOW)["counts"],
            {"active": 1, "inactive": 0})
        # re-import idempotent: kept, no corroboration inflation
        corr = me["facts"][0]["corroborations"]
        stats2 = app._import_facts_revive(me, [
            {"text": "quokka vet is on Tuesdays", "source": "taught"}])
        self.assertEqual(stats2["kept_current"], 1)
        self.assertEqual(me["facts"][0]["corroborations"], corr)
        self.assertEqual(len(me["facts"]), 1)

    def test_import_tombstone_never_kills_active_and_unmatched(self):
        me = me_with([{"text": "zebra dentist is on Fridays",
                       "source": "taught", "confidence": 0.95}])
        stats = app._import_facts_revive(me, [
            {"text": "zebra dentist is on Fridays",
             "superseded": True, "contradictions": 1},
            {"text": "mango stall opens at dawn",
             "source": "taught", "confidence": 0.95},
            {"text": "harbour ferry code is blue",
             "superseded": True}])
        self.assertEqual(stats["restored"], 2)  # two unmatched
        self.assertFalse(app._fact_superseded(me["facts"][0]))
        self.assertEqual(len(me["facts"]), 3)
        # imported expired copy does not revive local tombstone
        me2 = me_with([{"text": "mango stall opens at dawn",
                        "superseded": True, "contradictions": 1}])
        s2 = app._import_facts_revive(me2, [
            {"text": "mango stall opens at dawn",
             "expires": "2020-01-01"}])
        self.assertEqual(s2["revived"], 0)
        self.assertTrue(app._fact_superseded(me2["facts"][0]))

    def test_import_scope_preserved_on_revive(self):
        me = me_with([{"text": "harbour ferry code is blue",
                       "superseded": True, "contradictions": 1}])
        app._import_facts_revive(me, [
            {"text": "harbour ferry code is blue",
             "temporary": True, "thread_id": "chat-B",
             "expires": "2099-01-01"}])
        row = me["facts"][0]
        self.assertFalse(row["superseded"])
        self.assertTrue(row["temporary"])
        self.assertEqual(row["thread_id"], "chat-B")
        self.assertEqual(row["expires"], "2099-01-01")

    def test_correction_back_revives_no_duplicate(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("remember that rent is due on the 1st")["state"]["session"]
        app.chat("actually rent is due on the 3rd", sid)
        app.chat("actually rent is due on the 1st", sid)
        home = app.load_home()
        me = app._me_of(home, app.scope_of(sid, "")[0])
        self.assertEqual(texts(me).count("rent is due on the 1st"), 1)
        self.assertNotIn("rent is due on the 3rd", texts(me))
        row = [f for f in me["facts"]
               if app._fact_text(f) == "rent is due on the 1st"][0]
        self.assertFalse(app._fact_superseded(row))
        self.assertEqual(row["source"], "correction")

    def test_correction_superseded_tombstone_revives(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("remember that quokka vet is on Tuesdays")["state"]["session"]
        app.chat("that's wrong: quokka vet is on Tuesdays", sid)
        app.chat("actually quokka vet is on Tuesdays", sid)
        home = app.load_home()
        me = app._me_of(home, app.scope_of(sid, "")[0])
        self.assertEqual(
            texts(me).count("quokka vet is on Tuesdays"), 1)
        row = [f for f in me["facts"]
               if app._fact_text(f) == "quokka vet is on Tuesdays"][0]
        self.assertFalse(app._fact_superseded(row))

    def test_import_data_merge_revives(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("remember that zebra dentist is on Fridays")["state"]["session"]
        app.chat("that's wrong: zebra dentist is on Fridays", sid)
        payload = {"home": {"facts": [
            {"text": "zebra dentist is on Fridays",
             "source": "taught", "confidence": 0.95}]}}
        app.import_data(session=sid, payload=payload, mode="merge")
        home = app.load_home()
        me = app._me_of(home, app.scope_of(sid, "")[0])
        self.assertEqual(
            texts(me).count("zebra dentist is on Fridays"), 1)
        row = [f for f in me["facts"]
               if app._fact_text(f) == "zebra dentist is on Fridays"][0]
        self.assertFalse(app._fact_superseded(row))

if __name__ == "__main__":
    unittest.main()
