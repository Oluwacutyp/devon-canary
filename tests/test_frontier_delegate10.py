"""frontier-delegate10: durable receipt archive."""
import copy, json, os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
NOW = datetime(2026, 12, 31, 9, 0)
def me(auth="prepare"):
    return {"settings": {"proactive": True, "authority": auth},
            "tasks": [], "reminders": [],
            "delegate_ledger": [], "artifacts": []}
def fail_n(m, rid, n, msg="still failing"):
    def fail(me_, row_):
        raise ValueError(msg)
    for _ in range(n):
        app.delegate_run(m, runner=fail, now=NOW)
        app.delegate_transition(m, rid, "retry", now=NOW)
class ReceiptArchive(unittest.TestCase):
    def test_past_history_cap_attempt_one_survives(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 22)
        hist = app.delegate_receipt_history(m, row["id"])
        self.assertEqual(hist["history_count"], 22)
        self.assertEqual(hist["history_dropped"], 0)
        self.assertTrue(hist["history_complete"])
        self.assertEqual(hist["attempts"][0]["attempt"], 1)
        self.assertEqual(hist["attempts"][-1]["attempt"], 22)
        self.assertEqual(hist["archived_count"], 22)
        v = app.delegate_verify_receipt(
            m, row["id"], attempt=1)
        self.assertTrue(v["valid"])
        arch = app.delegate_receipt_archive(m, row["id"])
        self.assertTrue(arch["ok"])
        self.assertEqual(arch["counts"]["total"], 22)
        self.assertEqual(arch["counts"]["verified"], 22)
        self.assertEqual(arch["counts"]["invalid"], 0)
        self.assertTrue(arch["counts"]["complete"])
        # Archive chain links in order.
        entries = m["delegate_receipt_archive"]
        self.assertEqual(len(entries), 22)
        for prev, cur in zip(entries, entries[1:]):
            self.assertEqual(cur["archive_prev"],
                             prev["archive_hash"])
        ux = app.delegate_receipts_ux(m)
        self.assertEqual(ux["version"],
                         "delegate-receipts-v5")
        self.assertEqual(ux["counts"]["attempts_recorded"], 22)
        self.assertEqual(ux["counts"]["history_dropped"], 0)
        self.assertEqual(ux["counts"]["archive_total"], 22)
        self.assertEqual(ux["counts"]["archive_invalid"], 0)
        self.assertEqual(
            app.delegate_receipts_status()["version"],
            "delegate-receipts-v5")
        self.assertTrue(app.delegate_receipts_status()
                        ["receipt_archive"])
        self.assertFalse(app.delegate_receipts_status()
                         ["live"])
        out, tool = app.delegate_chat(
            m, "delegate receipt archive " + row["id"],
            "delegate receipt archive " + row["id"])
        self.assertEqual(tool, "delegate.receipt_archive")
        self.assertIn("22 archived attempt(s)", out)
        out, _ = app.delegate_chat(
            m, "delegate receipt archive",
            "delegate receipt archive")
        self.assertIn("Delegate receipt archive", out)
    def test_evicted_row_history_survives_ledger_cap(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        def fail(me_, row_):
            raise ValueError("evicted failure")
        app.delegate_run(m, runner=fail, now=NOW)
        app.delegate_transition(m, row["id"], "retry",
                                now=NOW)
        app.delegate_run(m, now=NOW)
        for i in range(105):
            app.delegate_enqueue(
                m, "Draft item %d" % i, now=NOW)
        self.assertFalse(any(
            r["id"] == row["id"]
            for r in app._delegate_rows(m)))
        hist = app.delegate_receipt_history(m, row["id"])
        self.assertTrue(hist["ok"])
        self.assertTrue(hist["evicted_from_ledger"])
        self.assertEqual(hist["history_count"], 2)
        self.assertTrue(hist["history_complete"])
        self.assertEqual(
            [a["outcome"] for a in hist["attempts"]],
            ["failed", "done"])
        self.assertTrue(app.delegate_verify_receipt(
            m, row["id"], attempt=1)["valid"])
        arch = app.delegate_receipt_archive(m, row["id"])
        self.assertEqual(arch["matched"], 2)
    def test_archive_survives_json_and_sanitize_roundtrip(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 3)
        restored = app._sanitize_me(
            json.loads(json.dumps(m)))
        hist = app.delegate_receipt_history(
            restored, row["id"])
        self.assertEqual(hist["history_count"], 3)
        self.assertEqual(hist["history_verified"], 3)
        self.assertIn("delegate_receipt_archive",
                      app._blank())
        self.assertEqual(
            app._blank()["delegate_receipt_archive"], [])
    def test_tampered_archive_invalid_never_proof(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 2)
        m["delegate_receipt_archive"][0]["receipt"][
            "summary"] = "tampered archived claim"
        arch = app.delegate_receipt_archive(m, row["id"])
        self.assertEqual(arch["counts"]["invalid"], 1)
        self.assertEqual(arch["entries"][0]
                         ["proof_status"], "invalid")
        hist = app.delegate_receipt_history(m, row["id"])
        self.assertEqual(hist["history_invalid"], 1)
        self.assertFalse(app.delegate_verify_receipt(
            m, row["id"], attempt=1)["valid"])
        ux = app.delegate_receipts_ux(
            m, filter="archive_invalid")
        self.assertEqual(ux["matched"], 1)
        self.assertEqual(ux["counts"]["archive_invalid"], 1)
        b = app.frontier_brief(m, now=NOW)
        self.assertEqual(
            b["delegate_receipt_archive"]["invalid"], 1)
        self.assertTrue(b["interrupt"])
        out, _ = app.delegate_chat(
            m, "delegate receipt archive " + row["id"],
            "delegate receipt archive " + row["id"])
        self.assertIn("INVALID — not proof", out)
    def test_forged_archive_sanitised_capped_scrubbed(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 1)
        good = copy.deepcopy(
            m["delegate_receipt_archive"][0])
        forged = []
        for i in range(510):
            e = copy.deepcopy(good)
            e["seq"] = i + 1
            e["receipt"] = dict(e["receipt"])
            e["receipt"]["hash"] = "%064x" % (i + 1)
            e["receipt"]["summary"] = \
                "api key is sk-live-1234567890"
            e["receipt"]["proof_ref"] = \
                "token: sk-live-1234567890abcdef"
            e["receipt"]["external"] = True
            e["archive_hash"] = "%064x" % (i + 1000)
            e["evil"] = "x" * 500
            forged.append(e)
        forged.append(dict(forged[0]))
        forged.append({"id": "d-x", "text": "bogus"})
        forged.append("not a dict")
        m["delegate_receipt_archive"] = forged
        clean = app._sanitize_me(copy.deepcopy(m))
        entries = clean["delegate_receipt_archive"]
        self.assertLessEqual(
            len(entries),
            app._DELEGATE_RECEIPT_ARCHIVE_CAP)
        self.assertGreaterEqual(
            clean.get("delegate_receipt_archive_dropped", 0),
            10)
        for e in entries:
            self.assertNotIn("evil", e)
            self.assertNotIn("sk-live",
                             e["receipt"]["summary"])
            self.assertNotIn(
                "sk-live",
                e["receipt"].get("proof_ref") or "")
        arch = app.delegate_receipt_archive(clean)
        self.assertEqual(arch["counts"]["invalid"],
                         arch["counts"]["total"])
        self.assertFalse(arch["counts"]["complete"])
    def test_exact_id_refusals_mutate_nothing(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 1)
        before = copy.deepcopy(m)
        for ref in ("plan", "all", "*", row["id"][:4],
                    "d-nope"):
            self.assertFalse(
                app.delegate_receipt_archive(m, ref)["ok"],
                ref)
            self.assertFalse(
                app.delegate_receipt_action(
                    m, ref, "receipt_archive")["ok"], ref)
        arch = app.delegate_receipt_archive(m, row["id"])
        self.assertTrue(arch["ok"])
        self.assertEqual(m, before)
    def test_import_export_never_restore_archive(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 1)
        self.assertIn("delegate_receipt_archive",
                      app._IMPORT_NEVER)
        snap = app._export_snapshot(m)
        self.assertNotIn("delegate_receipt_archive", snap)
        self.assertNotIn("delegate_ledger", snap)
        clean = app._import_clean(copy.deepcopy(m))
        self.assertNotIn("delegate_receipt_archive", clean)
        self.assertNotIn("delegate_ledger", clean)
    def test_legacy_history_backfills_on_next_write(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        def fail(me_, row_):
            raise ValueError("legacy failure")
        app.delegate_run(m, runner=fail, now=NOW)
        # Simulate a pre-archive saved home.
        m.pop("delegate_receipt_archive", None)
        arch = app.delegate_receipt_archive(m, row["id"])
        self.assertEqual(arch["matched"], 0)
        app.delegate_transition(m, row["id"], "retry",
                                now=NOW)
        app.delegate_run(m, now=NOW)
        arch = app.delegate_receipt_archive(m, row["id"])
        self.assertEqual(arch["matched"], 2)
        hist = app.delegate_receipt_history(m, row["id"])
        self.assertEqual(
            [a["outcome"] for a in hist["attempts"]],
            ["failed", "done"])
        self.assertTrue(hist["history_complete"])
    def test_external_archived_attempt_preserves_proof(self):
        m = me("delegate")
        def handler(me_, row):
            return {"ok": True, "summary": "sent externally",
                    "external_executed": True,
                    "proof_ref": "ext-789"}
        app.register_delegate_executor(
            "d10-ext", handler, authority="delegate",
            actions=("pay",), external=True)
        try:
            row = app.delegate_enqueue(
                m, "Pay rent", now=NOW,
                executor="d10-ext")["row"]
            app.delegate_transition(m, row["id"], "approve",
                                    now=NOW)
            app.delegate_run(m, now=NOW)
        finally:
            app.unregister_delegate_executor("d10-ext")
        arch = app.delegate_receipt_archive(m, row["id"])
        self.assertEqual(arch["matched"], 1)
        self.assertTrue(arch["entries"][0]["external"])
        self.assertEqual(arch["entries"][0]["proof_ref"],
                         "ext-789")
        self.assertTrue(arch["entries"][0]["verified"])
    def test_state_brief_status_surfaces(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 2)
        st = app._state_of(m, "owner", True, "owner")
        arch = st["delegate_ledger"]["receipt_archive"]
        self.assertEqual(arch["version"],
                         "delegate-receipts-v5")
        self.assertEqual(arch["counts"]["total"], 2)
        self.assertEqual(len(arch["entries"]), 2)
        b = app.frontier_brief(m, now=NOW)
        self.assertEqual(
            b["delegate_receipt_archive"]["total"], 2)
        self.assertEqual(
            b["delegate_receipt_archive"]["invalid"], 0)
        self.assertIn("Receipt archive:",
                      app._delegate_status_text(m))
        ux = app.delegate_receipts_ux(m, query="failing")
        self.assertEqual(ux["matched"], 1)
        ux = app.delegate_receipts_ux(m, filter="archived")
        self.assertEqual(ux["matched"], 1)
    def test_authority_door_and_card(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("hello")["state"]["session"]
        home = app.load_home()
        scope, _ = app.scope_of(sid, "")
        m = app._me_of(home, scope)
        m.setdefault("settings", {})["authority"] = "prepare"
        m["delegate_ledger"] = []; m["artifacts"] = []
        m["delegate_receipt_archive"] = []
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 2)
        app.save_home(home)
        with self.assertRaises(ValueError):
            app.authority_action("receipt_archive", sid, "",
                                 "plan")
        with self.assertRaises(ValueError):
            app.authority_action("receipt_archive", sid, "",
                                 "all")
        st = app.authority_action("receipt_archive", sid, "",
                                  row["id"])
        arch = st["delegate_receipt_result"]["archive"]
        self.assertEqual(arch["counts"]["total"], 2)
        self.assertEqual(arch["matched"], 2)
        st = app.authority_action("receipt_archive", sid, "",
                                  "")
        self.assertEqual(
            st["delegate_receipt_result"]["archive"]
            ["counts"]["total"], 2)
        page = app._html()
        self.assertIn("Delegate receipt archive", page)
        self.assertIn("renderDelegateReceiptArchive", page)
        self.assertIn("invalid entries are not proof", page)
if __name__ == "__main__":
    unittest.main()
