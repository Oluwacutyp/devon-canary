import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shape_guard

ROOT = os.path.join(os.path.dirname(__file__), "..")

class CapabilityReal2Test(unittest.TestCase):
    def test_classify_verdicts(self):
        cases = [
            ("our school student number: ST-1234", "redact"),
            ("my orbital docking number is DK-7788", "redact"),  # unseen kind
            ("public demo code is AB12", "keep"),
            ("foowork hush code is HS35", "keep"),
            ("my favourite number is 7", "pass"),
            ("the meeting is at noon", "pass"),
        ]
        for raw, want in cases:
            verdict, _ = shape_guard.classify(raw)
            self.assertEqual(want, verdict, raw)

    def test_kind_lexicon_deleted(self):
        src = open(os.path.join(ROOT, "shape_guard.py")).read()
        self.assertNotIn("_KINDS", src)
        self.assertNotIn("const kinds", src)

    def test_avatar_glassfx_early_blocks_wired(self):
        # Static wiring check: importing the mega-files here would run
        # their packed overlays; their own suites cover import in CI.
        for name, fn in (("avatar.py", "_clean_text"),
                         ("glassfx.py", "_label_ok")):
            src = open(os.path.join(ROOT, name), errors="replace").read()
            self.assertIn("capability-real2", src, name)
            self.assertIn("_shape_guard.classify", src, name)
            self.assertIn("def " + fn, src, name)

if __name__ == "__main__":
    unittest.main()
