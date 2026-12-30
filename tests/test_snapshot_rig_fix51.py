"""fix51 seed: organ snapshots truthful at head + rig legit exact-only.

Snapshot drift recurred again after fix49 (glassfx-v64/motion-v130
landed without refreshing app.py literals); the fix49 guard catches it
but only when run -- this seed is in the suite, so drift fails a suite.
Refresh via tools/check_organ_snapshots.py --fix.

Rig legit: exact benign compounds (secret garden, private school --
the _V27_BENIGN_FIELDS exact set) are legit image names, but a tail
extension (secret-garden-rose) is refused: legit is exact-only
(fix41). v57 layer had lost both directions: private-school refused
(claim), secret-garden-rose allowed (place-token legit).
"""
import importlib.util
import os
import pathlib
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_tool():
    path = os.path.join(ROOT, "tools", "check_organ_snapshots.py")
    spec = importlib.util.spec_from_file_location("check_organ_snapshots",
                                                  path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SnapshotRigFix51(unittest.TestCase):
    def test_organ_snapshots_no_drift(self):
        self.assertEqual(_load_tool().drift(pathlib.Path(ROOT)), [])

    def test_rig_legit_exact_allowed(self):
        import avatar
        parts = list(avatar.PARTS)
        for name in ("secret-garden.png", "private-school.png"):
            self.assertEqual(
                avatar.rig_plan(name, parts, 100, 100)["image"], name)

    def test_rig_legit_tail_refused(self):
        import avatar
        parts = list(avatar.PARTS)
        for name in ("secret-garden-rose.png", "private-school-rose.png"):
            with self.assertRaises(ValueError):
                avatar.rig_plan(name, parts, 100, 100)


if __name__ == "__main__":
    unittest.main()
