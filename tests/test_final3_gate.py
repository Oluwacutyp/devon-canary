import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class Final3Gate(unittest.TestCase):
    def test_plainify_preserves_lines_and_suggestions(self):
        t = ("Board ready.\nWhat would you like to do next?\n"
              "- Cash out\n- Play again")
        out = app._plainify(t, "mines")
        self.assertIn("\n- Cash out", out)
        self.assertIn("\n- Play again", out)
    def test_plainify_still_drops_internal(self):
        out = app._plainify("Hello there. gateway server_error failed.", "hi")
        self.assertIn("Hello", out)
        self.assertNotIn("gateway", out)
    def test_health_gamefx_marker(self):
        self.assertIn('_organ_status(_gamefx, "gamefx", "gamefx_status")', open(app.__file__).read())

if __name__ == "__main__":
    unittest.main()
