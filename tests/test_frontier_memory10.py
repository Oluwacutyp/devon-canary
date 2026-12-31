"""frontier-memory10: import identity tombstone reconcile.

Generic mechanism, unseen values: an active imported identity
revives a local tombstone with fresh meta (no stale contradiction
count / superseded flag sticking), an imported tombstone never
kills an active local value but restores provenance into a home
that has none, re-import is idempotent, and import cannot raise
the authority ceiling through settings."""
import copy, os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime(2026, 12, 31, 9, 0)

def me_with(identity=None, meta=None):
    return {"identity": dict(identity or {}),
            "identity_meta": copy.deepcopy(meta or {}),
            "identity_since": {}, "fact_history": [],
            "facts": [], "tasks": [], "reminders": [],
            "settings": {"authority": "observe"},
            "chats": [{"id": "chat-A"}, {"id": "chat-B"}]}

def tomb(value, contradictions=1):
    return {"source": "taught", "superseded": True,
            "superseded_value": value,
            "superseded_at": "2026-12-01 09:00 UTC",
            "contradictions": contradictions, "corroborations": 0}

class FrontierMemory10(unittest.TestCase):
    def test_active_import_revives_local_tombstone_fresh_meta(self):
        me = me_with(meta={"city": tomb("Quokka Bay")})
        stats = app._import_identity_reconcile(
            me, {"city": "Quokka Bay"},
            {"city": {"source": "taught", "corroborations": 2}},
            {"city": "2026-11-01 09:00 UTC"}, conflict="current")
        self.assertEqual(stats["revived"], 1)
        self.assertEqual(me["identity"]["city"], "Quokka Bay")
        meta = me["identity_meta"]["city"]
        self.assertFalse(meta["superseded"])
        self.assertEqual(meta["contradictions"], 0)
        self.assertEqual(meta["source"], "import")
        self.assertEqual(meta["superseded_from"], "Quokka Bay")
        self.assertEqual(app.active_identity(me, now=NOW)["city"],
                         "Quokka Bay")
        self.assertEqual(
            app.identity_provenance(me, now=NOW)["counts"],
            {"active": 1, "inactive": 0})
        # re-import idempotent: no corroboration inflation
        corr = meta["corroborations"]
        s2 = app._import_identity_reconcile(
            me, {"city": "Quokka Bay"}, {}, {}, conflict="current")
        self.assertEqual(s2["kept_current"], 1)
        self.assertEqual(me["identity_meta"]["city"]["corroborations"],
                         corr)

    def test_imported_different_value_replaces_tombstone(self):
        me = me_with(meta={"city": tomb("Quokka Bay")})
        stats = app._import_identity_reconcile(
            me, {"city": "Mango Harbour"}, {}, {}, conflict="current")
        self.assertEqual(stats["revived"], 1)
        self.assertEqual(me["identity"]["city"], "Mango Harbour")
        self.assertEqual(me["identity_meta"]["city"]["superseded_from"],
                         "Quokka Bay")
        self.assertTrue(any(h.get("was") == "Quokka Bay" and
                            h.get("now") == "Mango Harbour"
                            for h in me["fact_history"]))

    def test_imported_tombstone_never_kills_active_restores_empty(self):
        me = me_with({"city": "Quokka Bay"},
                     {"city": {"source": "taught",
                               "corroborations": 3}})
        stats = app._import_identity_reconcile(
            me, {}, {"city": tomb("Quokka Bay")}, {},
            conflict="import")
        self.assertEqual(me["identity"]["city"], "Quokka Bay")
        self.assertEqual(me["identity_meta"]["city"]["corroborations"], 3)
        self.assertEqual(stats["kept_current"], 1)
        # into a home with nothing: tombstone provenance restores
        me2 = me_with()
        s2 = app._import_identity_reconcile(
            me2, {}, {"city": tomb("Quokka Bay")}, {},
            conflict="current")
        self.assertEqual(s2["restored"], 1)
        self.assertNotIn("city", me2["identity"])
        prov = app.identity_provenance(me2, now=NOW)
        self.assertEqual(prov["counts"], {"active": 0, "inactive": 1})
        self.assertEqual(prov["inactive"][0]["excluded_reason"],
                         "contradicted")
        # re-import of same tombstone: kept, count not inflated
        s3 = app._import_identity_reconcile(
            me2, {}, {"city": tomb("Quokka Bay", contradictions=9)},
            {}, conflict="current")
        self.assertEqual(s3["kept_current"], 1)
        self.assertEqual(
            me2["identity_meta"]["city"]["contradictions"], 1)

    def test_expired_or_tombstoned_import_does_not_revive(self):
        me = me_with(meta={"city": tomb("Quokka Bay")})
        s = app._import_identity_reconcile(
            me, {"city": "Quokka Bay"},
            {"city": {"expires": "2020-01-01"}}, {},
            conflict="current")
        self.assertEqual(s["revived"], 0)
        self.assertNotIn("city", me["identity"])
        # identity value + its own superseded meta = tombstone
        me2 = me_with()
        app._import_identity_reconcile(
            me2, {"city": "Quokka Bay"},
            {"city": tomb("Quokka Bay")}, {}, conflict="current")
        self.assertNotIn("city", me2["identity"])
        self.assertEqual(
            app.identity_provenance(me2, now=NOW)["counts"],
            {"active": 0, "inactive": 1})

    def test_scope_preserved_counts_clamped_forged_skipped(self):
        me = me_with(meta={"city": tomb("Quokka Bay")})
        app._import_identity_reconcile(
            me, {"city": "Quokka Bay",
                 "api_token": "should-not-land",
                 "name": "[redacted]"},
            {"city": {"temporary": True, "thread_id": "chat-B",
                      "expires": "2099-01-01",
                      "corroborations": 10 ** 9,
                      "contradictions": 10 ** 9,
                      "evil_key": "x"}},
            {}, conflict="current")
        meta = me["identity_meta"]["city"]
        self.assertTrue(meta["temporary"])
        self.assertEqual(meta["thread_id"], "chat-B")
        self.assertLessEqual(meta["corroborations"], 1000)
        self.assertEqual(meta["contradictions"], 0)
        self.assertNotIn("evil_key", meta)
        self.assertNotIn("api_token", me["identity"])
        self.assertNotIn("name", me["identity"])
        # scoped to chat-B: not active elsewhere
        self.assertNotIn("city", app.active_identity(me, now=NOW))

    def test_conflict_policy_per_door(self):
        # delegate restore: current scalar wins
        me = me_with({"city": "Local Town"})
        app._import_identity_reconcile(
            me, {"city": "Backup Town"}, {}, {}, conflict="current")
        self.assertEqual(me["identity"]["city"], "Local Town")
        # explicit import merge: imported wins, history kept
        app._import_identity_reconcile(
            me, {"city": "Backup Town"}, {}, {}, conflict="import")
        self.assertEqual(me["identity"]["city"], "Backup Town")
        self.assertTrue(any(h.get("was") == "Local Town"
                            for h in me["fact_history"]))

    def test_import_data_end_to_end_and_settings_ceiling(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("i live in Quokka Bay")["state"]["session"]
        app.chat("that's wrong: my city is Quokka Bay", sid)
        home = app.load_home()
        me = app._me_of(home, app.scope_of(sid, "")[0])
        self.assertNotIn("city", me["identity"])
        authority_before = (me.get("settings") or {}).get("authority")
        payload = {"home": {
            "identity": {"city": "Quokka Bay"},
            "identity_meta": {"city": {"source": "taught"}},
            "settings": {"authority": "delegate",
                         "proactive": True, "theme": "aurora"}}}
        app.import_data(session=sid, payload=payload, mode="merge")
        home = app.load_home()
        me = app._me_of(home, app.scope_of(sid, "")[0])
        self.assertEqual(me["identity"]["city"], "Quokka Bay")
        self.assertFalse(me["identity_meta"]["city"]["superseded"])
        self.assertEqual(me["identity_meta"]["city"]["contradictions"], 0)
        self.assertEqual(me["settings"].get("authority"),
                         authority_before)
        self.assertNotEqual(me["settings"].get("authority"),
                            "delegate")
        self.assertNotEqual(me["settings"].get("proactive"), True)
        self.assertEqual(me["settings"]["theme"], "aurora")

    def test_delegate_import_handler_reconciles(self):
        # export a home whose city is active, restore into a home
        # where that city was contradicted: revive, fresh meta.
        src = me_with({"city": "Quokka Bay"},
                      {"city": {"source": "taught"}})
        src["artifacts"] = []
        out = app._local_export_handler_d7(src, {"text": "export"})
        self.assertTrue(out["ok"], out)
        dst = me_with(meta={"city": tomb("Quokka Bay")})
        dst["artifacts"] = src["artifacts"]
        res = app._local_import_handler_d7(dst, {"text": "restore"})
        self.assertTrue(res["ok"], res)
        self.assertEqual(dst["identity"]["city"], "Quokka Bay")
        self.assertFalse(dst["identity_meta"]["city"]["superseded"])
        self.assertEqual(dst["identity_meta"]["city"]["contradictions"], 0)

if __name__ == "__main__":
    unittest.main()
