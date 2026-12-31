import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))
import app
class Fix129(unittest.TestCase):
    def test_operator_surface_and_route(self):
        s = app._operator_surface(app._blank(), False)
        self.assertEqual(s["version"], "operator-runbook-v2-brain-stage")
        self.assertEqual(s["stages"], ["live_walk","demo_evidence","rehearse","brain_measure"])
        self.assertFalse(s["ran_in_app"]); self.assertFalse(s["demo_ready"])
        self.assertIn("tools/operator.py", s["one_command"])
        self.assertIn("brain_not_live", s["blockers"])
        d = app.chat("operator runbook")
        self.assertEqual(d["tool"], "demo.operator")
        self.assertEqual(d["state"]["operator"]["version"], s["version"])
    def test_provider_receipt_groq_only_no_fallback(self):
        old = app.MOCK; app.MOCK = False
        self.addCleanup(setattr, app, "MOCK", old)
        me = app._sanitize_me(app._blank(), "guest:test")
        import hashlib
        app.record_brain_provider_receipt(
            me, "groq", "openai/gpt-oss-120b", ["gemini","groq"], 10,
            {"prompt_tokens":1,"completion_tokens":1},
            hashlib.sha256(b"x").hexdigest(), True, 1000)
        pf = app._proof_drawer(me)
        self.assertTrue(pf["brain"]["live"])
        self.assertFalse(pf["brain"]["measurement"]["fallback_proven"])
        self.assertIn("brain_fallback_not_proven", pf["blockers"])
        with self.assertRaises(ValueError):
            app.record_brain_provider_receipt(
                "not-a-home", "gemini", "gemini-2.5-flash", ["gemini"], 10,
                {"prompt_tokens":1,"completion_tokens":1},
                hashlib.sha256(b"y").hexdigest(), True, 1000)
    def test_chat_stream_timeout_newer_spec(self):
        self.assertIn("fetchChatStream", app.HTML)
        self.assertIn('fetch("/api/chat"', app.HTML)
if __name__ == "__main__":
    unittest.main()
