import importlib.util, pathlib, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import app  # noqa: E402

HEAD = "a" * 40

def filled():
    packet = (ROOT / "docs/SUBMISSION-PACKET.md").read_text()
    rehearsal = (ROOT / "docs/SUBMISSION-REHEARSAL.md").read_text()
    packet = packet.replace("<FILL:exact-landed-main-full-40>", HEAD)
    packet = packet.replace("<FILL:test-count-at-packaged-head>", "200")
    rehearsal = rehearsal.replace("<FILL:exact-landed-main-full-40>", HEAD)
    rehearsal = rehearsal.replace(
        "<FILL:post-url-after-posting-tagging-flydotio>",
        "https://x.com/example/status/1")
    rehearsal = rehearsal.replace("<FILL:video-url-or-none>", "none")
    return packet, rehearsal

def checks(packet, rehearsal):
    spec = importlib.util.spec_from_file_location(
        "sr125", ROOT / "tools" / "submission_rehearsal.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return {c["check"]: c for c in mod._packet_checks(
        packet, rehearsal, "", HEAD, [], brain_pass=False)}

class Fix125(unittest.TestCase):
    def test_surfaces_exist_honest(self):
        s = app._submission_surface(app._blank(), False)
        self.assertEqual(s["version"],
                         "submission-rehearsal-v2-brain-stage")
        self.assertFalse(s["ran_in_app"])
        self.assertFalse(s["submit_allowed"])
        self.assertFalse(s["post_allowed"])
        self.assertFalse(s["rehearsal_ready"])
        self.assertIn("brain_not_live", s["blockers"])
        e = app._entry_surface(app._blank(), False)
        self.assertEqual(e["version"], "entry-readiness-v1")
        self.assertFalse(e["entry_ready"])
        self.assertFalse(e["submit_allowed"])
        self.assertFalse(e["ran_in_app"])
        v = app._evidence_surface(app._blank(), False)
        self.assertEqual(v["version"], "evidence-bundle-v1")
        self.assertFalse(v["bundle_ready"])
        self.assertFalse(v["submit_allowed"])
        self.assertFalse(v["ran_in_app"])
        self.assertEqual(len(v["hand_steps"]), 6)

    def test_chat_wiring_exact_phrases(self):
        d = app.chat("submission rehearsal")
        self.assertEqual(d["tool"], "demo.submission")
        self.assertEqual(d["state"]["submission"]["version"],
                         "submission-rehearsal-v2-brain-stage")
        self.assertIn("brain_not_live",
                      d["state"]["submission"]["blockers"])
        self.assertFalse(d["state"]["submission"]["rehearsal_ready"])
        self.assertEqual(app.chat("entry readiness")["tool"],
                         "demo.entry")
        self.assertEqual(app.chat("show evidence bundle")["tool"],
                         "demo.evidence")
        src = (ROOT / "app.py").read_text()
        self.assertIn("entry readiness|show entry readiness", src)
        self.assertIn("evidence bundle|show evidence bundle", src)
        self.assertIn('"evidence": _evidence_surface', src)

    def test_packet_checks_audit_hex_and_honest_brain(self):
        packet, rehearsal = filled()
        got = checks(packet, rehearsal)
        self.assertTrue(got["packet_head_exact"]["pass"], got)
        self.assertTrue(got["no_overclaim"]["pass"], got)

    def test_packet_checks_true_positives_still_flagged(self):
        packet, rehearsal = filled()
        stale = checks(packet + "\nHead `deadbeefcafe` shipped.\n",
                       rehearsal)
        self.assertFalse(stale["packet_head_exact"]["pass"])
        dressed = checks(packet + "\nThe live brain is proven.\n",
                         rehearsal)
        self.assertFalse(dressed["no_overclaim"]["pass"])

if __name__ == "__main__":
    unittest.main()
