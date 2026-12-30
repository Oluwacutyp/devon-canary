"""fix40 full sweep seed: organ status snapshots must not drift from
the real organs (avatar/glassfx/jianghu/motion version bumps landed
without refreshing app.py literals), and the composer node harness
must not pass the whole shell JS as a single argv (ARG_MAX)."""
import os, sys, tempfile, unittest
os.environ.setdefault("DEVON_MOCK", "1")
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix=".json"))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import app


class SweepFix40(unittest.TestCase):
    def test_avatar_snapshot_current(self):
        import avatar
        self.assertEqual(app._AVATAR_STATUS_SNAPSHOT["version"],
                         avatar.VERSION)

    def test_glassfx_snapshot_current(self):
        import glassfx
        self.assertTrue(app._ORGAN_STATUS_SNAPSHOTS["glassfx"]
                        .startswith(glassfx.VERSION))

    def test_jianghu_snapshot_current(self):
        import jianghu
        self.assertTrue(app._ORGAN_STATUS_SNAPSHOTS["jianghu"]
                        .startswith(jianghu.VERSION))

    def test_motion_snapshot_current(self):
        import motion
        self.assertTrue(motion.motion_status().startswith(
            app._ORGAN_STATUS_SNAPSHOTS["motion"].split(":")[0] + ":"))

    def test_composer_harness_no_argv_js(self):
        src = open(os.path.join(ROOT, "tests",
                                "test_p0_composer.py")).read()
        self.assertNotIn('"node", "-e", js', src)


if __name__ == "__main__":
    unittest.main()
