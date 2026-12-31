"""fix26 seed: registry/XPASS + defects the ZERO/registry sweep exposed."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app  # noqa: E402


class Fix26(unittest.TestCase):
    def test_ambiguous_multi_member_never_dropped(self):
        for s in ("time in lagos as well as london", "lagos & london time",
                  "lagos v london time", "lagos plus london time",
                  "lagos | london time", "times lagos london"):
            out = app.chat(s, tz="Africa/Lagos")
            self.assertEqual(out["tool"], "time", s)
            self.assertIn("ambiguous", out["reply"], s)
            self.assertIn("Africa/Lagos", out["reply"], s)

    def test_samarkand_canonical_zone(self):
        out = app.chat("time in samarkand", tz="Africa/Lagos")
        self.assertIn("Asia/Tashkent", out["reply"])

    def test_delete_active_chat_optimistic_not_blocked(self):
        # fix101 stale pin: chatsGo plain function wrapping async run().
        seg = app.HTML.split("function chatsGo")[1].split(
            "async function selectChat")[0]
        self.assertNotIn("inflight", seg)
        self.assertIn("optimisticChat", seg)

    def test_packet_no_overclaim_dressing(self):
        packet = open(os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "docs", "SUBMISSION-PACKET.md")).read().lower()
        self.assertNotIn("live groq brain", packet)
        self.assertNotIn("connector freshness", packet)

    def test_conftest_registry_no_stale_xpass_entries(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import conftest
        ids = {i for v in conftest.RESIDUALS.values() for i in v}
        # these pass at current head (fix26 sweep): strict XPASS risk
        for gone in ("test_brain_operator.py::BrainOperatorStage::"
                     "test_proof_drawer_fallback_blocker",
                     "test_demo_evidence_a11y.py::FreshScriptEarns::"
                     "test_say_lines_earn_judge_5_of_5",
                     "test_entry_readiness.py::EntryReadiness::"
                     "test_health_gate_fields",
                     "test_evidence_bundle.py::EvidenceBundle::"
                     "test_health_gate_fields"):
            self.assertFalse(any(gone in i for i in ids), gone)
