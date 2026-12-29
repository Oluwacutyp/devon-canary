import os, sys, tempfile, time, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class AxQaNeighbours(unittest.TestCase):
    def test_long_run_and_forms_linear(self):
        t0 = time.time()
        self.assertEqual(len(app._desplit_redact("a" * 50000)), 50000)
        app._parse_page("https://e.example/", "<form>" * 3000)
        self.assertLess(time.time() - t0, 10)
    def test_bare_text_between_paragraphs(self):
        md = app._page_markdown(
            "https://e.example/",
            "<main>INTRO text here<p>para one is here</p>"
            "MIDDLE text<p>para two</p>TAIL text</main>")
        for t in ("INTRO", "MIDDLE", "TAIL"):
            self.assertIn(t, md)
    def test_cue_list_still_redacts(self):
        r = app._desplit_redact(
            "my passphrase is history geography science mathematics")
        self.assertNotIn("geography", r)
        self.assertEqual(
            app._desplit_redact("Monday Tuesday Wednesday Thursday"),
            "Monday Tuesday Wednesday Thursday")
if __name__ == "__main__":
    unittest.main()
