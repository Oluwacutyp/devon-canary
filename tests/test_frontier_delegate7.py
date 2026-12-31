"""frontier-delegate7: chunked export/import."""
import copy, json, os, sys, tempfile, unittest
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
def large():
    m = me()
    m["tasks"] = [{"title": "task-%d-" % i + "x" * 80}
                  for i in range(250)]
    m["nested"] = {"api_token": "abc123secret", "note": "keep"}
    return m
def exported(m=None):
    m = m or large()
    app.delegate_enqueue(m, "Export my data", now=DAY)
    row = app.delegate_run(m, now=DAY)["ran"][0]
    assert row["state"] == "done", row
    return m, row
def manifest_of(m):
    art = [a for a in m["artifacts"] if a["kind"] == "export"][-1]
    return art, json.JSONDecoder().raw_decode(art["content"])[0]
def fresh_with(src):
    m = me()
    m["tasks"] = []
    m["identity"] = {"name": "B"}
    m["facts"] = []
    m["artifacts"] = [copy.deepcopy(a) for a in src["artifacts"]
                      if a["kind"] in ("export", "export-chunk")]
    return m
def restore(m):
    app.delegate_enqueue(m, "Restore my data", now=DAY)
    return app.delegate_run(m, now=DAY)["ran"][0]
class Chunked(unittest.TestCase):
    def test_large_export_chunks_not_truncated(self):
        m, row = exported()
        art, manifest = manifest_of(m)
        self.assertTrue(manifest["chunked"])
        self.assertFalse(manifest["snapshot_truncated"])
        self.assertGreater(manifest["bytes"], 18000)
        self.assertGreaterEqual(manifest["chunk_count"], 2)
        chunks = [a for a in m["artifacts"]
                  if a["kind"] == "export-chunk"]
        self.assertEqual(len(chunks), manifest["chunk_count"])
        self.assertEqual(m["artifacts"][-1]["kind"], "export")
        self.assertTrue(all(len(a["content"]) <= 20000
                            for a in m["artifacts"]))
        self.assertNotIn("abc123secret",
                         "".join(a["content"]
                                 for a in m["artifacts"]))
        self.assertTrue(app.delegate_verify_receipt(
            m, row["id"])["valid"])
    def test_chunked_roundtrip_restores_all(self):
        src, _ = exported()
        m = fresh_with(src)
        row = restore(m)
        self.assertEqual(row["state"], "done")
        self.assertEqual(row["receipt"]["executor"], "local-import")
        self.assertFalse(row["receipt"]["external"])
        self.assertTrue(app.delegate_verify_receipt(
            m, row["id"])["valid"])
        self.assertEqual(len(m["tasks"]), 250)
        self.assertEqual(m["tasks"][249]["title"],
                         "task-249-" + "x" * 80)
        self.assertEqual(m["identity"]["name"], "B")
        self.assertEqual(m["identity"]["city"], "Lagos")
        self.assertEqual(m["artifacts"][-1]["kind"], "import")
    def test_missing_chunk_restores_nothing(self):
        src, _ = exported()
        m = fresh_with(src)
        m["artifacts"] = [a for a in m["artifacts"]
                          if a["kind"] != "export-chunk"
                          or "chunk 1/" not in a["title"]]
        row = restore(m)
        self.assertEqual(row["state"], "blocked")
        self.assertIn("import_chunk_missing",
                      row["receipt"]["summary"])
        self.assertEqual(m["tasks"], [])
    def test_tampered_chunk_restores_nothing(self):
        src, _ = exported()
        m = fresh_with(src)
        chunk = [a for a in m["artifacts"]
                 if a["kind"] == "export-chunk"][0]
        chunk["content"] = chunk["content"].replace(
            "task-0-", "task-9-", 1)
        row = restore(m)
        self.assertEqual(row["state"], "blocked")
        self.assertIn("import_chunk_hash_mismatch",
                      row["receipt"]["summary"])
        self.assertEqual(m["tasks"], [])
    def test_small_export_legacy_single_artifact(self):
        m, _ = exported(me())
        art, manifest = manifest_of(m)
        self.assertFalse(manifest["chunked"])
        self.assertEqual([a for a in m["artifacts"]
                          if a["kind"] == "export-chunk"], [])
        fresh = fresh_with(m)
        row = restore(fresh)
        self.assertEqual(row["state"], "done")
        self.assertEqual(fresh["tasks"], [{"title": "rent"}])
    def test_reexport_does_not_recursively_bloat(self):
        m, _ = exported()
        count = len(m["artifacts"])
        _, manifest1 = manifest_of(m)
        exported(m)
        _, manifest2 = manifest_of(m)
        self.assertEqual(len(m["artifacts"]), count)
        self.assertEqual(manifest1["sha256"], manifest2["sha256"])
        self.assertEqual(manifest1["bytes"], manifest2["bytes"])
    def test_too_large_blocks_honestly(self):
        old = app._EXPORT_CHUNK_MAX
        app._EXPORT_CHUNK_MAX = 1
        try:
            m = large()
            app.delegate_enqueue(m, "Export my data", now=DAY)
            row = app.delegate_run(m, now=DAY)["ran"][0]
        finally:
            app._EXPORT_CHUNK_MAX = old
        self.assertEqual(row["state"], "blocked")
        self.assertIn("export_too_large_for_chunks",
                      row["receipt"]["summary"])
        self.assertEqual(m["artifacts"], [])
    def test_chunk_order_in_artifacts_irrelevant(self):
        src, _ = exported()
        m = fresh_with(src)
        m["artifacts"] = list(reversed(m["artifacts"]))
        row = restore(m)
        self.assertEqual(row["state"], "done")
        self.assertEqual(len(m["tasks"]), 250)
if __name__ == "__main__":
    unittest.main()
