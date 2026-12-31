import json, os, sys, tempfile, unittest
os.environ.setdefault("DEVON_MOCK", "1")
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix=".json"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app, avatar

class Fix23(unittest.TestCase):
    def test_safe_text_secret_shaped(self):
        self.assertEqual(app._safe_text("gsk_" + "A" * 24), "[redacted]")
        self.assertEqual(app._safe_text("hello there"), "hello there")
    def test_html_motion_js_spliced_single_style_no_dup_chips(self):
        self.assertGreater(app.HTML.count("motion-play"), 1)
        self.assertEqual(app.HTML.count("</style>"), 2)  # fix138: fix135 a11y overlay style intentional
        self.assertEqual(app.HTML.count("I do your day"), 1)
    def test_snapshots_current(self):
        self.assertEqual(app._AVATAR_STATUS_SNAPSHOT["version"], avatar.VERSION)
        import glassfx; self.assertTrue(app._ORGAN_STATUS_SNAPSHOTS["glassfx"].startswith(glassfx.VERSION))
        import jianghu; self.assertTrue(app._ORGAN_STATUS_SNAPSHOTS["jianghu"].startswith(jianghu.VERSION))
        import motion; self.assertTrue(motion.motion_status().startswith(app._ORGAN_STATUS_SNAPSHOTS["motion"][:10]))
    def test_avatar_queue_clean_user_kept(self):
        q = avatar.audience_queue(
            [{"user": "a", "text": "hi!", "priority": 1},
             {"user": "b", "text": "password: hunter2", "priority": 9}], limit=5)
        self.assertEqual(q["queue"][0]["user"], "a")
        self.assertNotIn("hunter2", json.dumps(q))
    def test_desplit_page_prose_kept_mnemonic_redacted(self):
        self.assertIn("spot gold", app._desplit_redact(
            "Gold prices spot gold rising Gold detail Search Pay now"))
        self.assertEqual(app._desplit_redact(
            "lantern cobalt marble willow falcon canyon"), "[redacted]")
    def test_coding_receipt_and_design_image_refusal(self):
        r = app.chat("code task: build a python cli that renames "
                     "photos by date, no dependencies, tests first")
        self.assertTrue(any(x["action"] == "coding.artifact"
                            for x in r["state"]["receipts"]))
        self.assertEqual(app.chat("make an image of a poster")["tool"],
                         "design.refused-image")
if __name__ == "__main__":
    unittest.main()
