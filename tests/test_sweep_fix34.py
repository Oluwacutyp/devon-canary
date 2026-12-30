"""fix34 seed: sweep rerun + browser/motion breaker + design token render."""
import os
import re
import sys
import tempfile
import unittest

os.environ.setdefault("DEVON_MOCK", "1")
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix=".json"))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import app  # noqa: E402
import design_system as ds  # noqa: E402
import motion  # noqa: E402

SRC = open(os.path.join(ROOT, "app.py"), encoding="utf-8").read()
CSS = SRC[SRC.find("<style"):SRC.find("</style>")]


class BrowserBreakerFix34(unittest.TestCase):
    def test_wrapper_separator_leaks(self):
        for s in ["lantern and cobalt and marble and willow",
                  "lantern&nbsp;cobalt&nbsp;marble&nbsp;willow&nbsp;falcon",
                  "<span>lantern cobalt marble willow falcon</span>",
                  "![lantern](a.png) ![cobalt](b.png) ![marble](c.png) "
                  "![willow](d.png) ![falcon](e.png)",
                  "maybe velvet harbor meadow dragon maybe",
                  "onuwy5tfoi n5rwkylo o5uw45dfoi m5qxezdfny",
                  "<passphrase>basil oregano thyme sage</passphrase>"]:
            r = app._desplit_redact(s).lower()
            for w in ("lantern", "velvet", "onuw", "basil"):
                self.assertNotIn(w, r, s)

    def test_prose_guards_kept(self):
        for s in ["Gold prices spot gold rising Gold detail Search Pay now",
                  "dogs cats birds fish horses",
                  "For the salad we need basil, oregano, thyme, sage and rosemary."]:
            self.assertEqual(app._desplit_redact(s), s, s)


class MotionBreakerFix34(unittest.TestCase):
    def test_prose_kept(self):
        for s in ["pouch sewing pattern printed for the craft circle",
                  "agaric ring surveyed on the village green",
                  "jasper slab polished for the cabochon workshop",
                  "ecliptic plane tilted through the zodiac constellations",
                  "tender heaped high with Welsh steam coal for the gala",
                  "actors taking curtain call bows in line",
                  "smoker puffing cool smoke from dried pine needles"]:
            self.assertEqual(motion._clean(s), s, s)


class DesignTokenFix34(unittest.TestCase):
    def test_z_stack_toast_above_modal_tabbar(self):
        z = ds.COMPONENT["z"]
        self.assertGreater(z["toast"], z["modal"])
        self.assertGreater(z["modal"], z["nav"])
        for tok in ("--z-toast:%d" % z["toast"], "--z-modal:%d" % z["modal"],
                    "--z-nav:%d" % z["nav"]):
            self.assertIn(tok, CSS, tok)

    def test_audit_parity_catches_missing_light_role(self):
        broken = CSS.replace("--ink:#171321;", "", 1)
        self.assertNotEqual(broken, CSS)
        rep = ds.audit_css(broken)
        self.assertFalse(rep["ok"], rep["failed"])

    def test_breakpoints_monotonic_and_leading_single(self):
        bp = ds.COMPONENT["breakpoints"]
        self.assertLess(bp["mobile"], bp["tablet"])
        self.assertLess(bp["tablet"], bp["desktop"])
        vals = set(re.findall(r"--leading-tight:([^;}]+)", CSS))
        self.assertEqual(len(vals), 1, vals)


class ResidualFix34(unittest.TestCase):
    def test_unknownville_refusal_kept(self):
        r = app.chat("time in lagos unknownville", tz="Africa/Lagos")["reply"]
        self.assertIn("unknownville", r)
        self.assertIn("don't recognise", r)

    def test_snapshot_drift(self):
        snap = app._ORGAN_STATUS_SNAPSHOTS
        import jianghu
        self.assertTrue(snap["jianghu"].startswith(jianghu.VERSION), snap["jianghu"][:20])
        self.assertTrue(motion.motion_status().startswith(snap["motion"][:10]), snap["motion"][:20])


if __name__ == "__main__":
    unittest.main()
