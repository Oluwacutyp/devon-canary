"""frontier-delegate9: receipt attempt history."""
import copy, os, sys, tempfile, unittest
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
def fail_then_succeed(m, text="Draft the plan"):
    row = app.delegate_enqueue(m, text, now=NOW)["row"]
    def fail(me_, row_):
        raise ValueError("first attempt exploded")
    app.delegate_run(m, runner=fail, now=NOW)
    app.delegate_transition(m, row["id"], "retry", now=NOW)
    app.delegate_run(m, now=NOW)
    return row["id"]
class ReceiptHistory(unittest.TestCase):
    def test_fail_retry_success_keeps_both_attempts(self):
        m = me(); rid = fail_then_succeed(m)
        row = app._delegate_rows(m)[0]
        self.assertEqual(row["attempts"], 2)
        self.assertEqual(len(row["receipt_history"]), 2)
        self.assertEqual(
            [r["outcome"] for r in row["receipt_history"]],
            ["failed", "done"])
        self.assertEqual(row["receipt"]["hash"],
                         row["receipt_history"][-1]["hash"])
        hist = app.delegate_receipt_history(m, rid)
        self.assertTrue(hist["ok"])
        self.assertEqual(hist["history_count"], 2)
        self.assertEqual(hist["history_verified"], 2)
        self.assertEqual(hist["history_invalid"], 0)
        self.assertTrue(hist["history_complete"])
        self.assertEqual(
            [a["attempt"] for a in hist["attempts"]], [1, 2])
        self.assertTrue(hist["attempts"][-1]["is_latest"])
        # The surviving receipt's prev link now resolves.
        ux = app.delegate_receipts_ux(m)
        self.assertEqual(ux["version"], "delegate-receipts-v3")
        self.assertEqual(ux["counts"]["attempts_recorded"], 2)
        self.assertEqual(ux["counts"]["history_verified"], 2)
        self.assertEqual(ux["counts"]["chain_unlinked"], 0)
        self.assertEqual(ux["counts"]["rows_with_history"], 1)
        d = ux["rows"][0]
        self.assertEqual(d["proof_status"], "verified")
        self.assertTrue(d["chain_linked"])
        self.assertEqual(d["history_count"], 2)
        # Verify a specific earlier attempt.
        v = app.delegate_verify_receipt(m, rid, attempt=1)
        self.assertTrue(v["valid"])
        self.assertEqual(v["attempt"]["outcome"], "failed")
        # State + brief surface the same history.
        st = app._state_of(m, "owner", True, "owner")
        srow = st["delegate_ledger"]["rows"][0]
        self.assertEqual(srow["receipt_history_count"], 2)
        self.assertEqual(srow["receipt_history_invalid"], 0)
        self.assertEqual(
            st["delegate_ledger"]["receipt_history"]
            ["counts"]["attempts_recorded"], 2)
        b = app.frontier_brief(m, now=NOW)
        self.assertEqual(
            b["delegate_receipt_history"]
            ["attempts_recorded"], 2)
        self.assertEqual(
            b["delegate_receipt_history"]["rows"][0]
            ["history_count"], 2)
        out, tool = app.delegate_chat(
            m, "delegate receipt history " + rid,
            "delegate receipt history " + rid)
        self.assertEqual(tool, "delegate.receipt_history")
        self.assertIn("attempt 1", out)
        self.assertIn("first attempt exploded", out)
        self.assertIn("attempt 2 (latest)", out)
        out, _ = app.delegate_chat(
            m, "verify delegate receipt " + rid + " attempt 1",
            "verify delegate receipt " + rid + " attempt 1")
        self.assertIn("Attempt receipt verified", out)
    def test_legacy_latest_only_migrates_and_preserves(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        def fail(me_, row_):
            raise ValueError("legacy failure")
        app.delegate_run(m, runner=fail, now=NOW)
        # Simulate a pre-history saved home.
        for r in m["delegate_ledger"]:
            r.pop("receipt_history", None)
            r.pop("receipt_history_dropped", None)
        hist = app.delegate_receipt_history(m, row["id"])
        self.assertEqual(hist["history_count"], 1)
        self.assertTrue(hist["history_complete"])
        app.delegate_transition(m, row["id"], "retry",
                                now=NOW)
        app.delegate_run(m, now=NOW)
        hist = app.delegate_receipt_history(m, row["id"])
        self.assertEqual(
            [a["outcome"] for a in hist["attempts"]],
            ["failed", "done"])
        self.assertEqual(hist["history_verified"], 2)
    def test_cap_archive_keeps_history_complete(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        def fail(me_, row_):
            raise ValueError("still failing")
        for _ in range(22):
            app.delegate_run(m, runner=fail, now=NOW)
            app.delegate_transition(m, row["id"], "retry",
                                    now=NOW)
        hist = app.delegate_receipt_history(m, row["id"])
        self.assertEqual(hist["history_count"], 22)
        self.assertEqual(hist["history_dropped"], 0)
        self.assertEqual(hist["attempts_total"], 22)
        self.assertTrue(hist["history_complete"])
        self.assertEqual(hist["attempts"][0]["attempt"], 1)
        self.assertEqual(hist["attempts"][-1]["attempt"], 22)
        ux = app.delegate_receipts_ux(m)
        self.assertEqual(ux["counts"]["history_dropped"], 0)
        self.assertEqual(ux["counts"]["history_incomplete"], 0)
        out, _ = app.delegate_chat(
            m, "delegate receipt history " + row["id"],
            "delegate receipt history " + row["id"])
        self.assertNotIn("history incomplete", out)
    def test_tampered_earlier_attempt_invalid_never_proof(self):
        m = me(); rid = fail_then_succeed(m)
        m["delegate_ledger"][0]["receipt_history"][0][
            "summary"] = "tampered earlier claim"
        hist = app.delegate_receipt_history(m, rid)
        self.assertEqual(hist["history_invalid"], 1)
        self.assertEqual(hist["history_verified"], 1)
        self.assertEqual(hist["attempts"][0]["proof_status"],
                         "invalid")
        self.assertTrue(hist["attempts"][-1]["verified"])
        v = app.delegate_verify_receipt(m, rid, attempt=1)
        self.assertFalse(v["valid"])
        ux = app.delegate_receipts_ux(
            m, filter="history_invalid")
        self.assertEqual(ux["matched"], 1)
        self.assertEqual(ux["counts"]["history_invalid"], 1)
        # Latest receipt itself is still verified.
        self.assertEqual(ux["counts"]["invalid"], 0)
        b = app.frontier_brief(m, now=NOW)
        self.assertEqual(
            b["delegate_receipt_history"]["history_invalid"],
            1)
        self.assertTrue(b["interrupt"])
        out, _ = app.delegate_chat(
            m, "delegate receipt history " + rid,
            "delegate receipt history " + rid)
        self.assertIn("INVALID — not proof", out)
    def test_forged_history_sanitised_capped_deduped(self):
        m = me(); rid = fail_then_succeed(m)
        good = copy.deepcopy(
            m["delegate_ledger"][0]["receipt_history"][0])
        forged = []
        for i in range(30):
            e = copy.deepcopy(good)
            e["hash"] = "%064x" % (i + 1)
            e["summary"] = "api key is sk-live-1234567890"
            e["proof_ref"] = "token: sk-live-1234567890abcdef"
            e["external"] = True
            e["evil"] = "x" * 500
            forged.append(e)
        forged.append(dict(forged[0]))  # duplicate hash
        forged.append({"outcome": "bogus", "hash": "zz"})
        forged.append("not a dict")
        m["delegate_ledger"][0]["receipt_history"] = forged
        m["delegate_ledger"][0]["attempts"] = 0
        row = app._delegate_rows(m)[0]
        self.assertLessEqual(len(row["receipt_history"]), 20)
        self.assertGreaterEqual(
            row.get("receipt_history_dropped", 0), 10)
        self.assertEqual(row["attempts"], 0)
        for e in row["receipt_history"]:
            self.assertNotIn("evil", e)
            self.assertNotIn("sk-live", e["summary"])
            self.assertNotIn("sk-live",
                             e.get("proof_ref") or "")
        hist = app.delegate_receipt_history(m, rid)
        self.assertGreaterEqual(hist["attempts_total"], 20)
        self.assertEqual(hist["history_invalid"],
                         hist["history_count"] - 2)
        self.assertFalse(hist["history_complete"])
    def test_exact_id_refusals_mutate_nothing(self):
        m = me(); rid = fail_then_succeed(m)
        before = copy.deepcopy(m)
        for ref in ("plan", "all", "*", rid[:4], "d-nope"):
            self.assertFalse(
                app.delegate_receipt_history(m, ref)["ok"],
                ref)
            self.assertFalse(
                app.delegate_receipt_action(
                    m, ref, "receipt_history")["ok"], ref)
        self.assertFalse(app.delegate_verify_receipt(
            m, rid, attempt=99)["valid"])
        self.assertFalse(app.delegate_verify_receipt(
            m, "plan", attempt=1)["valid"])
        hist = app.delegate_receipt_history(m, rid)
        self.assertTrue(hist["ok"])
        self.assertEqual(m, before)
        q = app.delegate_enqueue(m, "Draft later", now=NOW)
        empty = app.delegate_receipt_history(
            m, q["row"]["id"])
        self.assertTrue(empty["ok"])
        self.assertEqual(empty["history_count"], 0)
    def test_external_attempt_history_preserves_proof(self):
        m = me("delegate")
        calls = {"n": 0}
        def handler(me_, row):
            calls["n"] += 1
            if calls["n"] == 1:
                raise ValueError("external first failure")
            return {"ok": True, "summary": "sent externally",
                    "external_executed": True,
                    "proof_ref": "ext-456"}
        app.register_delegate_executor(
            "d9-ext", handler, authority="delegate",
            actions=("pay",), external=True)
        try:
            row = app.delegate_enqueue(
                m, "Pay rent", now=NOW,
                executor="d9-ext")["row"]
            app.delegate_transition(m, row["id"], "approve",
                                    now=NOW)
            app.delegate_run(m, now=NOW)
            app.delegate_transition(m, row["id"], "retry",
                                    now=NOW)
            app.delegate_run(m, now=NOW)
        finally:
            app.unregister_delegate_executor("d9-ext")
        hist = app.delegate_receipt_history(m, row["id"])
        self.assertEqual(
            [a["outcome"] for a in hist["attempts"]],
            ["failed", "done"])
        self.assertEqual(hist["history_verified"], 2)
        self.assertTrue(hist["attempts"][-1]["external"])
        self.assertEqual(hist["attempts"][-1]["proof_ref"],
                         "ext-456")
        self.assertFalse(hist["attempts"][-1]
                         ["proof_missing"])
    def test_query_searches_earlier_attempts_and_filters(self):
        m = me(); fail_then_succeed(m)
        app.delegate_enqueue(m, "Draft the budget", now=NOW)
        app.delegate_run(m, now=NOW)
        ux = app.delegate_receipts_ux(m, query="exploded")
        self.assertEqual(ux["matched"], 1)
        ux = app.delegate_receipts_ux(
            m, filter="multi_attempt")
        self.assertEqual(ux["matched"], 1)
        ux = app.delegate_receipts_ux(
            m, query="history_invalid")
        self.assertEqual(ux["matched"], 0)
        self.assertEqual(
            app.delegate_receipts_status()["version"],
            "delegate-receipts-v3")
        self.assertTrue(
            app.delegate_receipts_status()
            ["attempt_history"])
        self.assertFalse(
            app.delegate_receipts_status()["live"])
    def test_verify_only_run_appends_history(self):
        m = me()
        a = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        b = app.delegate_enqueue(
            m, "Draft the budget", now=NOW)["row"]
        def fail(me_, row_):
            raise ValueError("verify target failed")
        app.delegate_run(m, runner=fail, limit=1, now=NOW)
        app.delegate_transition(m, a["id"], "retry", now=NOW)
        out = app.delegate_verify_row(m, a["id"], now=NOW)
        self.assertTrue(out["verify_only"])
        self.assertEqual([r["id"] for r in out["ran"]],
                         [a["id"]])
        hist = app.delegate_receipt_history(m, a["id"])
        self.assertEqual(hist["history_count"], 2)
        other = app.delegate_receipt_history(m, b["id"])
        self.assertEqual(other["history_count"], 0)
    def test_minted_secret_summary_scrubbed_and_verifies(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        def fail(me_, row_):
            raise ValueError(
                "api key is sk-live-1234567890abcdef")
        app.delegate_run(m, runner=fail, now=NOW)
        hist = app.delegate_receipt_history(m, row["id"])
        self.assertNotIn("1234567890abcdef",
                         hist["attempts"][0]["summary"])
        self.assertTrue(hist["attempts"][0]["verified"])
        st = app._state_of(m, "owner", True, "owner")
        self.assertNotIn("1234567890abcdef", str(st))
    def test_authority_door_and_card(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("hello")["state"]["session"]
        home = app.load_home()
        scope, _ = app.scope_of(sid, "")
        m = app._me_of(home, scope)
        m.setdefault("settings", {})["authority"] = "prepare"
        m["delegate_ledger"] = []; m["artifacts"] = []
        rid = fail_then_succeed(m)
        app.save_home(home)
        with self.assertRaises(ValueError):
            app.authority_action("receipt_history", sid, "",
                                 "plan")
        with self.assertRaises(ValueError):
            app.authority_action("receipt_history", sid, "",
                                 "all")
        st = app.authority_action("receipt_history", sid, "",
                                  rid)
        hist = st["delegate_receipt_result"]["history"]
        self.assertEqual(hist["history_count"], 2)
        self.assertEqual(hist["history_invalid"], 0)
        page = app._html()
        self.assertIn("data-receipt-history-action", page)
        self.assertIn("Delegate receipt history", page)
        self.assertIn("renderDelegateReceiptHistory", page)
        self.assertIn("invalid attempts are not proof", page)
if __name__ == "__main__":
    unittest.main()
