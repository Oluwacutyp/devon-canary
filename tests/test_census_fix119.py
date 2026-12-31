"""fix119 seed: lazy bundle identity, legacy groq double,
rendered composer needles. Red on fix118 tree, green patched."""
import os, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("DEVON_MOCK", "1")
import app


class CensusFix119(unittest.TestCase):
    def test_bundle_identity_and_perf(self):
        page = app.HTML
        bundle = app._html_bundle()
        self.assertIs(bundle[0], page)
        self.assertIs(app._html_bundle(), bundle)
        perf = app.perf_stats()
        self.assertTrue(perf["shell_built"])
        self.assertEqual(perf["html_bytes"], len(page.encode()))
        self.assertEqual(perf["html_gzip_bytes"], len(bundle[1]))

    def test_legacy_groq_double_reached(self):
        orig_groq, orig_gw = app.groq_chat, app.brain_gateway
        orig_home = app.HOME_FILE
        try:
            app.HOME_FILE = os.path.join(tempfile.mkdtemp(), "home.json")
            app.brain_gateway = lambda: "http://gw"
            app.groq_chat = lambda me, msg, max_tokens=800: "Slow answer done."
            s = app.personal_state("")["session"]
            out = app.chat("tell me a long story about a river", s)
            self.assertEqual(out["reply"], "Slow answer done.")
        finally:
            app.groq_chat, app.brain_gateway = orig_groq, orig_gw
            app.HOME_FILE = orig_home

    def test_rendered_composer_needles(self):
        page = app.HTML
        self.assertIn("nb:_qNb||undefined", page)
        self.assertIn("vt:_qVt||undefined", page)

    def test_modern_groq_still_gets_stream_tokens(self):
        seen = {}
        def modern(me, msg, max_tokens=800, stream_tokens=False):
            seen["stream_tokens"] = stream_tokens
            return "ok"
        self.assertEqual(
            app._f117_stream_call(modern, {}, "hi", stream_tokens=True), "ok")
        self.assertIs(seen["stream_tokens"], True)


if __name__ == "__main__":
    unittest.main()
