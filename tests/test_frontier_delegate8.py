"""frontier-delegate8: delegate receipts UX."""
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
def ran(m, *texts):
    ids = []
    for t in texts:
        ids.append(app.delegate_enqueue(m, t, now=NOW)
                   ["row"]["id"])
    app.delegate_run(m, now=NOW, limit=10)
    return ids
class ReceiptsUx(unittest.TestCase):
    def test_descriptor_verified_detail_and_chain(self):
        m = me(); a, b = ran(m, "Draft the plan",
                             "Draft the budget outline")
        ux = app.delegate_receipts_ux(m)
        self.assertEqual(ux["version"],
                         "delegate-receipts-v4")
        self.assertEqual(ux["counts"]["verified"], 2)
        self.assertEqual(ux["counts"]["invalid"], 0)
        self.assertEqual(ux["counts"]["done"], 2)
        d = {r["id"]: r for r in ux["rows"]}[b]
        self.assertTrue(d["verified"])
        self.assertEqual(d["proof_status"], "verified")
        self.assertTrue(d["chain_linked"])
        self.assertEqual(d["executor"], "delegate-executor")
        self.assertFalse(d["external"])
        self.assertTrue(d["artifact_id"])
        self.assertEqual(d["options"], ["verify"])
        self.assertFalse(ux["live"])
    def test_tampered_invalid_never_proof(self):
        m = me(); (a,) = ran(m, "Draft the plan")
        m["delegate_ledger"][0]["receipt"]["summary"] = \
            "tampered claim"
        ux = app.delegate_receipts_ux(m)
        self.assertEqual(ux["counts"]["invalid"], 1)
        d = ux["rows"][0]
        self.assertFalse(d["verified"])
        self.assertEqual(d["proof_status"], "invalid")
        self.assertEqual(d["reason"], "hash_mismatch")
        out, tool = app.delegate_chat(
            m, "delegate receipts", "delegate receipts")
        self.assertEqual(tool, "delegate.receipts")
        self.assertIn("INVALID", out)
        self.assertIn("not proof", out)
        st = app._state_of(m, "owner", True, "owner")
        row = st["delegate_ledger"]["rows"][0]
        self.assertFalse(row["receipt_verified"])
        self.assertEqual(row["receipt_proof_status"],
                         "invalid")
        self.assertEqual(
            st["delegate_ledger"]["receipt_ux"]
            ["counts"]["invalid"], 1)
        # Brief verified list still excludes it.
        self.assertEqual(
            app.frontier_brief(m, now=NOW)
            ["delegate_receipts"], [])
    def test_query_filter_limit(self):
        m = me(); ran(m, "Draft the plan",
                      "Draft the budget outline",
                      "Summarise the roadmap")
        m["delegate_ledger"][1]["receipt"]["summary"] = "x"
        self.assertEqual(
            app.delegate_receipts_ux(m, query="budget")
            ["matched"], 1)
        self.assertEqual(
            app.delegate_receipts_ux(m, filter="invalid")
            ["matched"], 1)
        self.assertEqual(
            app.delegate_receipts_ux(m, query="invalid")
            ["matched"], 1)
        self.assertEqual(
            app.delegate_receipts_ux(m, filter="local")
            ["matched"], 3)
        ux = app.delegate_receipts_ux(m, limit=2)
        self.assertEqual(ux["shown"], 2)
        self.assertEqual(ux["truncated"], 1)
        self.assertEqual(
            app.delegate_receipts_ux(m, filter="bogus")
            ["matched"], 0)
    def test_exact_verify_mutates_nothing_refusals(self):
        m = me(); (a,) = ran(m, "Draft the plan")
        before = copy.deepcopy(m)
        out = app.delegate_receipt_action(m, a)
        self.assertTrue(out["ok"]); self.assertTrue(out["valid"])
        self.assertEqual(m, before)
        for ref in ("plan", "all", "*", a[:4], "d-nope"):
            self.assertFalse(
                app.delegate_receipt_action(m, ref)["ok"],
                ref)
        self.assertEqual(m, before)
        q = app.delegate_enqueue(m, "Draft later", now=NOW)
        self.assertEqual(app.delegate_receipt_action(
            m, q["row"]["id"])["reason"], "no_receipt")
    def test_chat_list_detail_verify(self):
        m = me(); (a,) = ran(m, "Draft the plan")
        out, _ = app.delegate_chat(
            m, "delegate receipts verified",
            "delegate receipts verified")
        self.assertIn("1 verified", out)
        self.assertIn("✓ verified", out)
        out, _ = app.delegate_chat(
            m, "verify delegate receipt " + a,
            "verify delegate receipt " + a)
        self.assertIn("Receipt verified", out)
        out, _ = app.delegate_chat(
            m, "delegate receipt " + a,
            "delegate receipt " + a)
        self.assertIn("attempts 1", out)
        out, _ = app.delegate_chat(
            m, "verify delegate receipt plan",
            "verify delegate receipt plan")
        self.assertIn("exact delegate id only", out)
    def test_external_proof_and_missing_named(self):
        m = me("delegate")
        def handler(me_, row):
            return {"ok": True, "summary": "sent externally",
                    "external_executed": True,
                    "proof_ref": "ext-123"}
        app.register_delegate_executor(
            "d8-ext", handler, authority="delegate",
            actions=("pay",), external=True)
        try:
            row = app.delegate_enqueue(
                m, "Pay rent", now=NOW,
                executor="d8-ext")["row"]
            app.delegate_transition(m, row["id"], "approve",
                                    now=NOW)
            app.delegate_run(m, now=NOW)
        finally:
            app.unregister_delegate_executor("d8-ext")
        d = app.delegate_receipts_ux(m)["rows"][0]
        self.assertTrue(d["external"])
        self.assertEqual(d["proof_ref"], "ext-123")
        self.assertFalse(d["proof_missing"])
        self.assertTrue(d["verified"])
        # Forged external receipt without proof is named.
        m["delegate_ledger"][0]["receipt"]["proof_ref"] = ""
        d = app.delegate_receipts_ux(m)["rows"][0]
        self.assertTrue(d["proof_missing"])
        self.assertFalse(d["verified"])
    def test_chain_unlinked_named(self):
        m = me(); a, b = ran(m, "Draft the plan",
                             "Draft the budget outline")
        # Delete the first row: second receipt hash still
        # recomputes but its prev link is gone.
        m["delegate_ledger"] = [
            r for r in m["delegate_ledger"] if r["id"] == b]
        ux = app.delegate_receipts_ux(m)
        self.assertEqual(ux["counts"]["chain_unlinked"], 1)
        self.assertEqual(ux["rows"][0]["proof_status"],
                         "chain_unlinked")
        out, _ = app.delegate_chat(
            m, "delegate receipts", "delegate receipts")
        self.assertIn("chain unlinked", out)
    def test_authority_door_and_card(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("hello")["state"]["session"]
        home = app.load_home()
        scope, _ = app.scope_of(sid, "")
        m = app._me_of(home, scope)
        m.setdefault("settings", {})["authority"] = "prepare"
        m["delegate_ledger"] = []; m["artifacts"] = []
        row = app.delegate_enqueue(m, "Draft the plan",
                                   now=NOW)["row"]
        app.delegate_run(m, now=NOW)
        app.save_home(home)
        with self.assertRaises(ValueError):
            app.authority_action("verify_receipt", sid, "",
                                 "plan")
        with self.assertRaises(ValueError):
            app.authority_action("verify_receipt", sid, "",
                                 "all")
        st = app.authority_action("verify_receipt", sid, "",
                                  row["id"])
        self.assertTrue(
            st["delegate_receipt_result"]["valid"])
        st = app.authority_action("list_receipts", sid, "",
                                  "verified")
        self.assertEqual(
            st["delegate_receipt_result"]["receipts"]
            ["matched"], 1)
        page = app._html()
        self.assertIn("data-receipt-action", page)
        self.assertIn("Delegate receipts", page)
        self.assertIn("INVALID — not proof", page)
        self.assertIn("renderDelegateReceipts", page)
    def test_status_and_empty(self):
        self.assertEqual(app.delegate_receipts_status()
                         ["version"], "delegate-receipts-v4")
        self.assertFalse(app.delegate_receipts_status()
                         ["live"])
        out, _ = app.delegate_chat(
            me(), "delegate receipts", "delegate receipts")
        self.assertIn("No delegate receipts yet", out)
if __name__ == "__main__":
    unittest.main()
