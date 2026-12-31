import os, pathlib, sys, tempfile, unittest
os.environ.setdefault("DEVON_MOCK", "1")
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix=".json"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
APP = pathlib.Path(__file__).resolve().parents[1] / "app.py"
class CensusFix117(unittest.TestCase):
    """fix117 census real-fail closures (safe low-radius set)."""
    def _groq(self, byok):
        orig = (app.brain_gateway, app._byok_chat, app._groq_post)
        app.brain_gateway = lambda: "http://gateway.invalid"
        app._byok_chat = byok
        app._groq_post = lambda gw, payload: {
            "choices": [{"message": {"content": "hi there"}}],
            "usage": {}}
        me = {"identity": {}, "tasks": [], "chat": [],
              "settings": {}, "facts": []}
        try:
            return app.groq_chat(me, "say hi")
        finally:
            app.brain_gateway, app._byok_chat, app._groq_post = orig
    def test_legacy_byok_three_arg_tolerated(self):
        out = self._groq(lambda me, messages, max_tokens: None)
        self.assertIn("hi there", out)
    def test_modern_byok_receives_stream_tokens(self):
        seen = {}
        def byok(me, messages, max_tokens, stream_tokens=None):
            seen["stream_tokens"] = stream_tokens
            return "byok reply"
        out = self._groq(byok)
        self.assertEqual(out, "byok reply")
        self.assertIn("stream_tokens", seen)
    def test_page_game_marker_in_source(self):
        self.assertIn('id="page-game"', APP.read_text())
    def test_shape_guard_version_v2(self):
        import shape_guard
        self.assertEqual("shape-guard-v2",
                         shape_guard.shape_guard_status()["version"])
if __name__ == "__main__":
    unittest.main()
