"""frontier-delegate11: external receipt archive export."""
import copy, json, os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
NOW = datetime(2026, 12, 31, 9, 0)
def me(auth="prepare"):
    return {"settings": {"proactive": True,
                         "authority": auth},
            "tasks": [], "reminders": [],
            "delegate_ledger": [], "artifacts": []}
def fail_n(m, rid, n, msg="still failing"):
    def fail(me_, row_):
        raise ValueError(msg)
    for _ in range(n):
        app.delegate_run(m, runner=fail, now=NOW)
        app.delegate_transition(m, rid, "retry", now=NOW)
class ArchiveExport(unittest.TestCase):
    def test_bundle_verifies_offline_and_tamper_invalid(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 3)
        before = copy.deepcopy(m)
        bundle = app.delegate_receipt_archive_export(
            m, now=NOW)
        self.assertEqual(m, before)  # unmarked: no mutate
        self.assertTrue(bundle["ok"])
        man = bundle["manifest"]
        self.assertEqual(
            (man["from_seq"], man["to_seq"], man["count"]),
            (1, 3, 3))
        self.assertEqual(
            (man["verified"], man["invalid"]), (3, 0))
        self.assertTrue(man["complete"])
        self.assertIn("not_a_signature", man["hash_kind"])
        v = app.delegate_receipt_archive_verify_export(
            json.dumps(bundle))
        self.assertTrue(v["valid"], v)
        self.assertEqual(v["proof_status"],
                         "self_consistent_not_genuine")
        self.assertFalse(v["genuine"])
        self.assertFalse(v["live"])
        for mutate in (
                lambda b: b["entries"][0]["receipt"]
                .update(summary="tampered claim"),
                lambda b: b["manifest"].update(count=99),
                lambda b: b["entries"].pop(),
                lambda b: b["entries"][1].update(
                    archive_prev="0" * 64),
                lambda b: b["manifest"].update(
                    head_hash="f" * 64)):
            bad = copy.deepcopy(bundle)
            mutate(bad)
            v = app.delegate_receipt_archive_verify_export(
                bad)
            self.assertFalse(v["valid"], v)
            self.assertEqual(v["proof_status"], "invalid")
        self.assertFalse(
            app.delegate_receipt_archive_verify_export(
                "not json")["valid"])
        self.assertFalse(
            app.delegate_receipt_archive_verify_export(
                {"format": "x"})["valid"])
    def test_incremental_watermark_and_continuity(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 2)
        out = app.delegate_receipt_archive_export_action(
            m, now=NOW)
        self.assertTrue(out["ok"])
        self.assertEqual(out["exported"], 2)
        self.assertTrue(out["marked"])
        self.assertTrue(out["artifact_ids"])
        self.assertEqual(
            out["export_status"]["exported_seq"], 2)
        self.assertEqual(
            out["export_status"]["unexported"], 0)
        # Artifact parts reassemble to a verifying bundle.
        parts = []
        for aid in out["artifact_ids"]:
            art = next(a for a in m["artifacts"]
                       if a["id"] == aid)
            head, _, chunk = art["content"].partition("\n")
            parts.append((json.loads(head)["part"], chunk))
        text = "".join(c for _, c in sorted(parts))
        v1 = app.delegate_receipt_archive_verify_export(
            text)
        self.assertTrue(v1["valid"], v1)
        # Second export: only new entries, chain continues.
        fail_n(m, row["id"], 2)
        b2 = app.delegate_receipt_archive_export(m, now=NOW)
        self.assertEqual(
            (b2["manifest"]["from_seq"],
             b2["manifest"]["to_seq"]), (3, 4))
        self.assertEqual(b2["manifest"]["prev_hash"],
                         v1["head_hash"])
        v2 = app.delegate_receipt_archive_verify_export(
            b2, expected_prev=v1["head_hash"])
        self.assertTrue(v2["valid"], v2)
        vbad = app.delegate_receipt_archive_verify_export(
            b2, expected_prev="0" * 64)
        self.assertFalse(vbad["valid"])
        self.assertIn("continuity", vbad["reason"])
        # Re-export from old since never rewinds watermark.
        app.delegate_receipt_archive_export_action(m, now=NOW)
        self.assertEqual(
            m["delegate_receipt_archive_exported_seq"], 4)
        again = app.delegate_receipt_archive_export(
            m, since_seq=0, mark=True, now=NOW)
        self.assertFalse(again["marked"])
        self.assertEqual(
            m["delegate_receipt_archive_exported_seq"], 4)
        # Empty export saves nothing, marks nothing.
        n_arts = len(m["artifacts"])
        out = app.delegate_receipt_archive_export_action(
            m, now=NOW)
        self.assertEqual(out["exported"], 0)
        self.assertEqual(len(m["artifacts"]), n_arts)
    def test_gap_recorded_when_entries_dropped_unexported(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 2)
        # Simulate past-cap truncation: seq 1-2 dropped.
        entries = m["delegate_receipt_archive"]
        for e in entries:
            e["seq"] += 2
            e["archive_hash"] = app._d10_archive_hash(e)
        entries[1]["archive_prev"] = \
            entries[0]["archive_hash"]
        entries[1]["archive_hash"] = \
            app._d10_archive_hash(entries[1])
        m["delegate_receipt_archive_dropped"] = 2
        st = app._d11_export_status(m)
        self.assertEqual(st["dropped_unexported"], 2)
        self.assertFalse(st["complete"])
        b = app.frontier_brief(m, now=NOW)
        self.assertTrue(b["interrupt"])
        bundle = app.delegate_receipt_archive_export(
            m, now=NOW)
        self.assertEqual(bundle["manifest"]["gap_before"], 2)
        self.assertFalse(bundle["manifest"]["complete"])
        v = app.delegate_receipt_archive_verify_export(
            bundle)
        self.assertTrue(v["valid"], v)
        self.assertFalse(v["complete"])
        self.assertEqual(v["gap_before"], 2)
        out, tool = app.delegate_chat(
            m, "export delegate receipt archive",
            "export delegate receipt archive")
        self.assertEqual(
            tool, "delegate.receipt_archive_export")
        self.assertIn("gap before: 2", out)
        self.assertEqual(
            m["delegate_receipt_archive_export_gap"], 2)
        st = app._d11_export_status(m)
        self.assertEqual(st["export_gap"], 2)
        self.assertEqual(st["dropped_unexported"], 0)
        self.assertFalse(st["complete"])
    def test_invalid_entries_exported_labelled_never_proof(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 2)
        m["delegate_receipt_archive"][0]["receipt"][
            "summary"] = "tampered archived claim"
        bundle = app.delegate_receipt_archive_export(
            m, now=NOW)
        self.assertEqual(bundle["manifest"]["invalid"], 1)
        v = app.delegate_receipt_archive_verify_export(
            bundle)
        self.assertFalse(v["valid"])
        self.assertEqual(v["invalid"], 1)
    def test_watermark_sanitize_import_export_guards(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 2)
        app.delegate_receipt_archive_export_action(m, now=NOW)
        restored = app._sanitize_me(
            json.loads(json.dumps(m)))
        self.assertEqual(
            restored[
                "delegate_receipt_archive_exported_seq"], 2)
        self.assertEqual(
            app._d11_export_status(restored)["unexported"], 0)
        # Forged watermark past everything archived clamps.
        forged = copy.deepcopy(m)
        forged["delegate_receipt_archive_exported_seq"] = \
            999999
        clean = app._sanitize_me(forged)
        self.assertLessEqual(
            clean["delegate_receipt_archive_exported_seq"], 2)
        for k in app._D11_WM_KEYS:
            self.assertIn(k, app._IMPORT_NEVER)
        snap = app._export_snapshot(m)
        clean_import = app._import_clean(copy.deepcopy(m))
        for k in app._D11_WM_KEYS:
            self.assertNotIn(k, snap)
            self.assertNotIn(k, clean_import)
        self.assertEqual(
            app._blank()[
                "delegate_receipt_archive_exported_seq"], 0)
    def test_surfaces_chat_ux_brief_state_card(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 2)
        ux = app.delegate_receipts_ux(m)
        self.assertEqual(ux["version"],
                         "delegate-receipts-v6")
        self.assertEqual(
            ux["counts"]["archive_unexported"], 2)
        self.assertTrue(ux["archive_export"]["needs_export"])
        st = app.delegate_receipts_status()
        self.assertEqual(st["version"],
                         "delegate-receipts-v6")
        self.assertTrue(st["archive_export"])
        self.assertTrue(st["archive_export_offline_verify"])
        self.assertFalse(st["live"])
        out, tool = app.delegate_chat(
            m, "delegate receipt archive export status",
            "delegate receipt archive export status")
        self.assertIn("2 unexported", out)
        b = app.frontier_brief(m, now=NOW)
        self.assertEqual(
            b["delegate_receipt_archive"]["version"],
            "delegate-receipts-v6")
        self.assertEqual(
            b["delegate_receipt_archive"]["export"]
            ["unexported"], 2)
        act = app.delegate_receipt_action(
            m, "", "export_status")
        self.assertTrue(act["ok"])
        self.assertEqual(
            act["export_status"]["unexported"], 2)
        page, _gz, _etag = app._html_bundle()
        self.assertIn("renderDelegateArchiveExport", page)
        self.assertIn("data-archive-export", page)
        self.assertIn("export_receipt_archive", page)
    def test_chunked_large_export_reassembles(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan " + "x" * 80, now=NOW)["row"]
        fail_n(m, row["id"], 60,
               msg="failure detail " + "y" * 120)
        out = app.delegate_receipt_archive_export_action(
            m, now=NOW)
        self.assertEqual(out["exported"], 60)
        self.assertGreater(len(out["artifact_ids"]), 1)
        parts = []
        for aid in out["artifact_ids"]:
            art = next(a for a in m["artifacts"]
                       if a["id"] == aid)
            self.assertLessEqual(len(art["content"]), 20000)
            head, _, chunk = art["content"].partition("\n")
            hdr = json.loads(head)
            self.assertEqual(
                hdr["bundle_hash"],
                out["manifest"]["bundle_hash"])
            parts.append((hdr["part"], chunk))
        text = "".join(c for _, c in sorted(parts))
        v = app.delegate_receipt_archive_verify_export(text)
        self.assertTrue(v["valid"], v)
        self.assertEqual(v["count"], 60)
if __name__ == "__main__":
    unittest.main()
