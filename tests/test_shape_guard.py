import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shape_guard

class ShapeGuardTest(unittest.TestCase):
    def test_unseen_labelled_private_redacts_value_keeps_label(self):
        for raw, val in [
            ("my zzzville orbital registry number is ZX-9911", "ZX-9911"),
            ("our school student number: ST-1234", "ST-1234"),
            ("my clinic patient id is P-7788 please", "P-7788"),
            ("my passport number is XUK123456", "XUK123456"),
            ("our harbour member code = MB-42", "MB-42"),
        ]:
            out, findings = shape_guard.guard_text(raw)
            self.assertNotIn(val, out, raw)
            self.assertIn("[redacted]", out, raw)
            self.assertTrue(findings, raw)
            self.assertNotIn(val, str(findings), raw)

    def test_public_code_shapes_keep_verbatim_any_subject(self):
        for raw in ("foowork hush code is HS35", "barbazwork whisper code is WB26",
                    "public demo code is AB12", "example code is XY9"):
            self.assertEqual(raw, shape_guard.guard(raw), raw)

    def test_labelled_secret_and_assignments(self):
        for raw, val in [("api key is abcdef123456", "abcdef123456"),
                         ("password: hunter2value", "hunter2value"),
                         ("MY_TOKEN=zzz999", "zzz999"),
                         ("X-App-Secret: qqq111", "qqq111"),
                         ("session_token=www222; Path=/", "www222")]:
            self.assertNotIn(val, shape_guard.guard(raw), raw)

    def test_ordinary_prose_untouched(self):
        raw = "the meeting is at noon and the code review went well"
        self.assertEqual(raw, shape_guard.guard(raw))

    def test_js_mirror_present(self):
        self.assertIn("ShapeGuard", shape_guard.SHAPE_GUARD_JS)
        self.assertEqual("shape-guard-v1", shape_guard.shape_guard_status()["version"])

if __name__ == "__main__":
    unittest.main()
