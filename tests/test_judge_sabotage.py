"""Judge sabotage port: catch/repair/reexecute/receipts + app API."""
import os, sys
os.environ.setdefault("DEVON_MOCK", "1")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import tempfile
import unittest
from pathlib import Path

from judge_sabotage import (
    judge_sabotage, judge_sabotage_is_write, format_judge_sabotage)
import app


class TestJudgeSabotage(unittest.TestCase):
    def setUp(self):
        self.store = tempfile.mkdtemp()

    def run_(self, action, **kw):
        kw.setdefault("store_path", self.store)
        return judge_sabotage(action, **kw)

    def test_judge_flip_byte_full_loop(self):
        out = self.run_("judge", mode="flip_byte",
                        content="judge artifact alpha beta alpha\n")
        self.assertTrue(out["ok"], out)
        self.assertTrue(out["caught"])
        self.assertIn("artifact_hash_mismatch", out["findings"])
        self.assertTrue(out["repaired"])
        self.assertTrue(out["identical"])
        self.assertFalse(out["fixture"])
        self.assertEqual(out["receipts"],
                         ["seal", "tamper_detected", "repair",
                          "reexecute"])
        self.assertTrue(out["chain"]["ok"])
        self.assertGreaterEqual(out["total_latency_ms"], 0)
        self.assertIn("detect", out["latency_ms"])

    def test_judge_each_sabotage_mode_caught(self):
        for mode in ("truncate", "swap", "delete",
                     "forge_manifest", "replay_receipt"):
            out = self.run_("judge", name=f"a-{mode}", mode=mode,
                            content="external bytes here\n")
            self.assertTrue(out["caught"], (mode, out))
            self.assertTrue(out["identical"], (mode, out))

    def test_tamper_vault_repair_refuses_poison(self):
        out = self.run_("judge", mode="tamper_vault",
                        content="vault guard\n")
        self.assertTrue(out["caught"])
        self.assertFalse(out["ok"])
        self.assertIn("vault", out["error"])

    def test_external_tamper_outside_process_caught(self):
        self.run_("seal", content="sealed external\n")
        p = Path(self.store) / "judge-artifact.artifact"
        p.write_bytes(b"judge edited this directly\n")
        v = self.run_("verify")
        self.assertTrue(v["tampered"])
        self.assertNotEqual(v["expected_sha256"],
                            v["actual_sha256"])
        r = self.run_("repair")
        self.assertTrue(r["identical"])
        self.assertEqual(p.read_bytes(), b"sealed external\n")

    def test_fixture_labelled_and_latency_budget(self):
        out = self.run_("judge", budget_ms=60000)
        self.assertTrue(out["fixture"])
        self.assertTrue(out["within_budget"])
        lat = self.run_("latency", budget_ms=60000)
        self.assertIn("reexecute", lat["stage_latency_ms"])
        self.assertTrue(lat["within_budget"])

    def test_op_id_dedupes_repair(self):
        self.run_("seal", content="once only\n")
        self.run_("sabotage", mode="swap")
        first = self.run_("repair", op_id="op-1")
        second = self.run_("repair", op_id="op-1")
        self.assertTrue(first["repaired"])
        self.assertTrue(second["deduped"])

    def test_chain_verify_and_receipts(self):
        self.run_("judge", content="chain me\n")
        vc = self.run_("verify_chain")
        self.assertTrue(vc["chain"]["ok"])
        self.assertEqual(vc["chain"]["receipts"], 4)
        rec = self.run_("receipts")
        stages = [r["stage"] for r in rec["receipts"]]
        self.assertEqual(stages[-1], "reexecute")
        for r in rec["receipts"]:
            self.assertIn("latency_ms", r)
            self.assertIn("receipt_hash", r)

    def test_caps_refuse_not_clamp(self):
        big = self.run_("seal", content="x" * 1_000_001)
        self.assertFalse(big["ok"])
        self.assertEqual(big["error_kind"], "refused")
        bad = self.run_("seal", name="../escape", content="x")
        self.assertFalse(bad["ok"])
        mode = self.run_("judge", mode="explode")
        self.assertFalse(mode["ok"])

    def test_secret_refused_not_echoed(self):
        secret = "ghp_" + "A" * 30
        out = self.run_("seal", content=f"key {secret}")
        self.assertFalse(out["ok"])
        self.assertNotIn(secret, str(out))

    def test_write_classification_and_format(self):
        self.assertTrue(judge_sabotage_is_write("judge"))
        self.assertTrue(judge_sabotage_is_write("seal"))
        self.assertFalse(judge_sabotage_is_write("verify"))
        out = self.run_("judge", content="format me\n")
        txt = format_judge_sabotage(out)
        self.assertIn("caught=True", txt)
        self.assertIn("identical=True", txt)

    def test_untampered_repair_is_noop_identical(self):
        self.run_("seal", content="clean\n")
        r = self.run_("repair")
        self.assertFalse(r["tampered"])
        self.assertTrue(r["identical"])

    def test_unknown_action_named(self):
        out = self.run_("dance")
        self.assertFalse(out["ok"])
        self.assertIn("judge", out["error"])


    def test_garbage_mode_seals_nothing_and_secret_kv_refused(self):
        out = self.run_("judge", name="g1", mode="explode",
                        content="x\n")
        self.assertFalse(out["ok"])
        self.assertIn("nothing sealed", out["error"])
        self.assertFalse(self.run_("status", name="g1")["sealed"])
        sec = self.run_("seal", name="g2",
                        content="api_key=FAKESECRET123456 alpha")
        self.assertFalse(sec["ok"])
        self.assertNotIn("FAKESECRET123456", str(sec))
    def test_budget_must_be_finite(self):
        for bad in (float("nan"), float("inf"), float("-inf")):
            out = self.run_("latency", budget_ms=bad)
            self.assertFalse(out["ok"], bad)
            self.assertIn("finite", out["error"])
    def test_corrupt_manifest_and_ledger_named_not_crash(self):
        self.run_("seal", name="c1", content="alpha beta")
        (Path(self.store) / "c1.manifest.json").write_text("[1,2]")
        v = self.run_("verify", name="c1")
        self.assertTrue(v["tampered"])
        self.assertIn("manifest_unreadable", v["findings"])
        self.run_("seal", name="c2", content="alpha beta")
        (Path(self.store) / "c2.ledger.json").write_text('["x"]')
        v2 = self.run_("verify", name="c2")
        self.assertTrue(v2["tampered"])
        self.assertIn("seal_receipt_missing", v2["findings"])
        self.assertEqual(
            self.run_("verify_chain", name="c2")["chain"]["receipts"], 0)

class TestJudgeApi(unittest.TestCase):
    def test_app_judge_api_and_write_gate(self):
        out = app.judge_api({"action": "judge", "mode": "swap",
                             "content": "api artifact\n",
                             "name": "api-judge-test"})
        self.assertTrue(out["ok"], out)
        self.assertTrue(out["caught"]); self.assertTrue(out["identical"])
        with self.assertRaises(ValueError):
            app.judge_api({"action": "seal"}, write=False)
        st = app.judge_api({"action": "status", "name": "api-judge-test"},
                           write=False)
        self.assertTrue(st["sealed"]); self.assertFalse(st["tampered"])
    def test_ui_has_judge_demo(self):
        for marker in ("Judge sabotage", "judgeGo", "/api/judge",
                       "tamper_vault", "forge_manifest"):
            self.assertIn(marker, app.HTML)

if __name__ == "__main__":
    unittest.main()
