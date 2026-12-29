"""Research blocked/generic + brain fallback receipts (2026-12-29).

Live shapes: research Blocked with no findings then generic
unsourced advice; brain fallback had no receipt organ for the
actual BYOK -> Groq ladder -> Gemini chain.
"""
import copy
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
import app  # noqa: E402

SOURCES = [
    {"id": "S1", "title": "Gold price today", "url": "https://example.com/gold",
     "publisher": "example.com", "date": "2026-12-29", "kind": "web",
     "text": "Gold traded at a record level as investors sought safety "
             "amid rate uncertainty and central bank buying continued."},
    {"id": "S2", "title": "Central bank gold buying", "url": "https://example.org/cb",
     "publisher": "example.org", "date": "2026-12-28", "kind": "web",
     "text": "Central banks added to reserves for a third straight "
             "quarter, supporting demand for the metal."},
]


class BrainReceipts(unittest.TestCase):
    def setUp(self):
        self.mock = app.MOCK
        app.MOCK = False
        self.me = app._sanitize_me(app._blank(), "guest:brain2")

    def tearDown(self):
        app.MOCK = self.mock

    def test_chain_actual_and_fallback_proven_by_attempts(self):
        chain = app._brain_chain(self.me)
        self.assertTrue(chain)
        self.assertEqual(chain[0]["provider"], "groq")
        app.record_brain_receipt(self.me, "groq", "openai/gpt-oss-20b",
                                 attempts=["openai/gpt-oss-120b (429 TPD)"],
                                 ok=True, latency_ms=900,
                                 usage={"prompt_tokens": 10,
                                        "completion_tokens": 5})
        surf = app._brain_surface(self.me)
        self.assertTrue(surf["live"])
        self.assertEqual(surf["measurement"]["legs_present"], ["groq"])
        self.assertTrue(surf["measurement"]["fallback_proven"])
        self.assertEqual(surf["version"], "brain-fallback-receipts-v2")

    def test_forged_and_stale_earn_nothing(self):
        app.record_brain_receipt(self.me, "groq", "m", ok=True)
        forged = copy.deepcopy(self.me)
        forged["brain_receipts"][-1]["latency_ms"] = 1
        self.assertEqual(
            app._brain_surface(forged)["measurement"]["legs_present"], [])
        stale = copy.deepcopy(self.me)
        row = stale["brain_receipts"][-1]
        row["fresh_at"] = int(time.time()) - 7200
        row["hash"] = app._brain_receipt_hash(row)
        self.assertEqual(
            app._brain_surface(stale)["measurement"]["legs_present"], [])

    def test_exhausted_receipt_not_live_leg_and_secret_redacted(self):
        app.record_brain_receipt(
            self.me, "none", "", ok=False,
            attempts=["groq (429 TPD)"], error="key gsk_" + "A" * 24)
        surf = app._brain_surface(self.me)
        self.assertEqual(surf["measurement"]["legs_present"], [])
        self.assertNotIn("gsk_", str(self.me["brain_receipts"]))


class ResearchHonesty(unittest.TestCase):
    def setUp(self):
        self.me = app._sanitize_me(app._blank(), "guest:research2")

    def test_empty_sources_blocked_not_generic(self):
        with mock.patch.object(app, "_research_collect",
                               return_value=([], ["web"])):
            with self.assertRaises(RuntimeError) as cm:
                app.tool_research("gold price outlook")
        self.assertIn("no findings claimed", str(cm.exception))

    def test_partial_reply_compact_sourced_evidence(self):
        with mock.patch.object(app, "_research_collect",
                               return_value=(SOURCES, ["web"])), \
             mock.patch.object(app, "_research_synthesize",
                               side_effect=RuntimeError("429 rate limit")):
            reply, tool, job = app.research_job(
                self.me, "research gold price drivers in depth", False)
        self.assertEqual(job["status"], "partial")
        self.assertIn("Partial", reply)
        self.assertIn("Compact sourced evidence", reply)
        self.assertIn("[S1] Gold price today", reply)
        self.assertIn("https://example.com/gold", reply)
        self.assertIn("no synthesized findings are claimed", reply)
        self.assertTrue(job["receipt"])

    def test_blocked_research_no_generic_advice(self):
        with mock.patch.object(app, "_research_collect",
                               side_effect=RuntimeError("all engines blocked")):
            reply, tool, job = app.research_job(
                self.me, "research gold price drivers in depth", False)
        self.assertEqual(job["status"], "blocked")
        self.assertIn("Blocked", reply)
        self.assertIn("no findings are claimed", reply)
        self.assertTrue(job["receipt"])


if __name__ == "__main__":
    unittest.main()
