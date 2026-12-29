"""Lazy organs v2 + deferred shell bundle + lazy greet/brief regex.

import app must not import sibling organs, splice/gzip the shell, or
compile the greet/brief patterns. Health status snapshots must not
drift from the real organs. app.HTML must still be the exact spliced
page on first access.
"""
import os, subprocess, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("DEVON_MOCK", "1")

ORGANS = ["motion", "glassfx", "gamefx", "callauth", "silenttech",
          "jianghu", "mined", "judge_sabotage", "browser_deck",
          "avatar", "fyp"]


class LazyOrgansShell(unittest.TestCase):
    def test_import_loads_no_organs_shell_or_greet_re(self):
        code = (
            "import sys, app\n"
            f"organs = {[m for m in ORGANS]!r}\n"
            "loaded = [m for m in organs if m in sys.modules]\n"
            "assert not loaded, loaded\n"
            "assert app._HTML_BUNDLE is None\n"
            "assert app._SW_BUNDLE is None\n"
            "assert app._GREET_RE._compiled is None\n"
            "assert app._BRIEF_RE._compiled is None\n"
            "perf = app.perf_stats()\n"
            "assert perf['shell_built'] is False, perf\n"
            "assert perf['html_bytes'] is None, perf\n"
            "print('ok')\n")
        r = subprocess.run([sys.executable, "-B", "-W", "ignore", "-c", code],
                           cwd=ROOT, capture_output=True, text=True,
                           timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        self.assertIn("ok", r.stdout)

    def test_status_snapshots_no_drift(self):
        import app
        import callauth, silenttech, glassfx, jianghu, motion, gamefx
        real = {
            "callauth": callauth.callauth_status(),
            "silenttech": silenttech.silenttech_status(),
            "glassfx": glassfx.glassfx_status(),
            "jianghu": jianghu.jianghu_status(),
            "motion": motion.motion_status(),
            "gamefx": gamefx.gamefx_status(),
        }
        self.assertEqual(app._ORGAN_STATUS_SNAPSHOTS, real)

    def test_snapshot_copy_safety(self):
        import app
        snap = app._organ_status(app._silenttech, "silenttech",
                                 "silenttech_status")
        if isinstance(snap, dict):
            snap["actions"].append("mutated")
            again = app._organ_status(app._silenttech, "silenttech",
                                      "silenttech_status")
            self.assertNotIn("mutated", again["actions"])

    def test_html_spliced_on_access_and_cached(self):
        import app
        page = app.HTML
        self.assertTrue(page.startswith("<!doctype html>"))
        self.assertIn("</html>", page)
        # splice markers from motion/gamefx/glassfx organs present
        self.assertGreater(len(page), len(app._HTML_SHELL))
        bundle = app._html_bundle()
        self.assertIs(bundle[0], page)
        self.assertIs(app._html_bundle(), bundle)
        self.assertGreater(len(bundle[1]), 0)
        self.assertTrue(bundle[2].startswith('"'))
        perf = app.perf_stats()
        self.assertTrue(perf["shell_built"])
        self.assertEqual(perf["html_bytes"], len(page.encode()))
        self.assertEqual(perf["html_gzip_bytes"], len(bundle[1]))

    def test_sw_bundle_lazy_and_stable(self):
        import app
        gz, etag = app._sw_bundle()
        self.assertGreater(len(gz), 0)
        self.assertEqual(app._sw_bundle(), (gz, etag))
        self.assertIn("devon-v", app.SW_JS)

    def test_greet_brief_lazy_re_behavior(self):
        import app
        self.assertTrue(app._GREET_RE.fullmatch("hello"))
        self.assertFalse(app._GREET_RE.fullmatch("hello world this is long"))
        self.assertTrue(app._BRIEF_RE.fullmatch("brief me"))
        self.assertGreater(len(app._GREET_RE.pattern), 10000)
        self.assertGreater(len(app._BRIEF_RE.pattern), 5000)

    def test_judge_mined_first_use(self):
        import app
        self.assertIsInstance(app.judge_sabotage_is_write("read"), bool)


if __name__ == "__main__":
    unittest.main()
