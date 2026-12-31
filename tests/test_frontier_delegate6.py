"""frontier-delegate6: local import/restore connector."""
import hashlib, json, os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
DAY = datetime(2026, 12, 31, 9, 0)
def me(auth="delegate"):
    return {"settings": {"proactive": True, "authority": auth,
                         "delegate_schedule": {"enabled": True}},
            "tasks": [{"title": "rent"}], "reminders": [],
            "delegate_ledger": [], "artifacts": [],
            "identity": {"name": "A", "city": "Lagos"},
            "facts": ["likes tea"]}
def exported(m=None):
    m = m or me()
    app.delegate_enqueue(m, "Export my data", now=DAY)
    app.delegate_run(m, now=DAY)
    return m
def fresh_with_export(src):
    m = me()
    m["tasks"] = []
    m["identity"] = {"name": "B"}
    m["facts"] = []
    m["artifacts"] = [dict(a) for a in src["artifacts"]
                      if a["kind"] == "export"]
    return m
class LocalImport(unittest.TestCase):
    def test_registered_at_import_local(self):
        ex = {e["name"]: e for e in app.delegate_executors(me())}
        self.assertIn("local-import", ex)
        self.assertFalse(ex["local-import"]["external"])
        self.assertEqual(ex["local-import"]["authority"], "execute")
        self.assertNotIn("handler", ex["local-import"])
    def test_import_is_execute_level(self):
        self.assertEqual(app.authority_required("Restore my data"),
                         "execute")
        self.assertEqual(app.authority_required("Import my backup"),
                         "execute")
    def test_roundtrip_restores_missing_keeps_current(self):
        m = fresh_with_export(exported())
        out = app.delegate_enqueue(m, "Restore my data", now=DAY)
        self.assertEqual(out["row"]["state"], "queued")
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertEqual(row["state"], "done")
        self.assertEqual(row["receipt"]["executor"], "local-import")
        self.assertFalse(row["receipt"]["external"])
        self.assertTrue(app.delegate_verify_receipt(m, row["id"])["valid"])
        self.assertEqual(m["tasks"], [{"title": "rent"}])
        self.assertEqual(m["facts"], ["likes tea"])
        # current scalar wins, missing filled
        self.assertEqual(m["identity"]["name"], "B")
        self.assertEqual(m["identity"]["city"], "Lagos")
        self.assertEqual(m["artifacts"][-1]["kind"], "import")
    def test_idempotent_second_restore(self):
        m = fresh_with_export(exported())
        app.delegate_enqueue(m, "Restore my data", now=DAY)
        app.delegate_run(m, now=DAY)
        tasks = list(m["tasks"]); facts = list(m["facts"])
        app.delegate_enqueue(m, "Restore my data", now=DAY)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertEqual(row["state"], "done")
        self.assertEqual(m["tasks"], tasks)
        self.assertEqual(m["facts"], facts)
    def test_tampered_snapshot_restores_nothing(self):
        m = fresh_with_export(exported())
        art = m["artifacts"][0]
        art["content"] = art["content"].replace("rent", "free")
        app.delegate_enqueue(m, "Restore my data", now=DAY)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertEqual(row["state"], "blocked")
        self.assertIn("import_hash_mismatch",
                      row["receipt"]["summary"])
        self.assertEqual(m["tasks"], [])
    def test_forged_snapshot_cannot_mint_secrets_or_authority(self):
        snap = {"tasks": [{"title": "x"}],
                "connectors": {"k": "v"},
                "nested": {"api_token": "abc123secret"},
                "delegate_ledger": [{"id": "forged"}],
                "settings": {"authority": "delegate",
                             "theme": "dark"}}
        canonical = json.dumps(snap, sort_keys=True)
        manifest = {"kind": "local-export",
                    "sha256": hashlib.sha256(
                        canonical.encode()).hexdigest(),
                    "bytes": len(canonical.encode()),
                    "counts": {}, "external": False,
                    "snapshot_truncated": False}
        m = me(auth="execute")
        m["settings"] = {"authority": "execute"}
        m["tasks"] = []
        m["artifacts"] = [{"id": "exp1", "kind": "export",
                           "title": "Data export forged",
                           "content": json.dumps(manifest)
                           + "\n" + canonical}]
        app.delegate_enqueue(m, "Restore my data", now=DAY)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertEqual(row["state"], "done")
        self.assertEqual(m["tasks"], [{"title": "x"}])
        self.assertNotIn("connectors", m)
        # secret survives only inside the source artifact itself
        self.assertEqual(m.get("nested"), {})
        self.assertNotIn("abc123secret", json.dumps(
            {k: v for k, v in m.items() if k != "artifacts"}))
        self.assertEqual(m["settings"]["authority"], "execute")
        self.assertEqual(m["settings"]["theme"], "dark")
        self.assertNotIn("forged",
                         [r.get("id") for r in m["delegate_ledger"]])
    def test_no_export_blocks_honestly(self):
        m = me()
        app.delegate_enqueue(m, "Restore my data", now=DAY)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertEqual(row["state"], "blocked")
        self.assertIn("no_export_artifact", row["receipt"]["summary"])
    def test_below_ceiling_waits_and_disable_gates(self):
        m = fresh_with_export(exported())
        m["settings"]["authority"] = "recommend"
        out = app.delegate_enqueue(m, "Restore my data", now=DAY)
        self.assertEqual(out["row"]["state"], "waiting_approval")
        self.assertEqual(m["tasks"], [])
        m2 = fresh_with_export(exported())
        app.delegate_executor_set_enabled(m2, "local-import", False)
        app.delegate_enqueue(m2, "Restore my data", now=DAY)
        row = app.delegate_run(m2, now=DAY)["ran"][0]
        self.assertEqual(row["state"], "blocked")
        self.assertEqual(m2["tasks"], [])
if __name__ == "__main__":
    unittest.main()
