"""Lazy fyp/avatar organs: import app must not load them.

fyp.py + avatar.py cost ~0.64-0.75s of import time and are only
touched by their action endpoints and health status. They now
materialize on first action use; health serves a status snapshot
that this test drift-guards against the real status, so a version
bump in either organ fails here until the snapshot is updated.
"""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import app  # noqa: E402


def _run(code):
    out = subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT,
                         capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-1000:]
    return out.stdout.strip()


class LazyFypAvatar(unittest.TestCase):
    def test_import_does_not_load_organs(self):
        out = _run("import sys, app; "
                   "print('fyp' in sys.modules, 'avatar' in sys.modules, "
                   "app._fyp._loaded, app._avatar._loaded)")
        self.assertEqual(out, "False False False False")

    def test_health_status_snapshot_no_load_and_no_drift(self):
        # Snapshot served without loading either organ...
        out = _run("import sys, app, json; "
                   "print(json.dumps(app._fyp_status(), sort_keys=True)); "
                   "print(json.dumps(app._avatar_status(), sort_keys=True)); "
                   "print('fyp' in sys.modules, 'avatar' in sys.modules)")
        fyp_snap, avatar_snap, loaded = out.splitlines()
        self.assertEqual(loaded, "False False")
        # ...and identical to the real organs' status (drift guard).
        import avatar
        import fyp
        import json
        self.assertEqual(json.loads(fyp_snap), fyp.fyp_status())
        self.assertEqual(json.loads(avatar_snap), avatar.avatar_status())

    def test_snapshot_is_a_copy(self):
        snap = app._fyp_status()
        snap["themes"].append("mutated")
        self.assertNotIn("mutated", app._fyp_status()["themes"])
        snap = app._avatar_status()
        snap["combos"].append("mutated")
        self.assertNotIn("mutated", app._avatar_status()["combos"])

    def test_first_action_use_loads_and_works(self):
        out = _run(
            "import sys, app; "
            "r = app._fyp.fyp_action('catalog', {}); "
            "print(len(r['themes']), 'fyp' in sys.modules, "
            "app._fyp._loaded, app._avatar._loaded); "
            "r = app._avatar.avatar_action('catalog', {}); "
            "print(sorted(r), 'avatar' in sys.modules, app._avatar._loaded); "
            "print(app._fyp_status() == app._fyp.fyp_status(), "
            "app._avatar_status() == app._avatar.avatar_status())")
        lines = out.splitlines()
        self.assertEqual(lines[0], "10 True True False")
        self.assertEqual(lines[1], "['combos', 'projects'] True True")
        self.assertEqual(lines[2], "True True")

    def test_api_endpoints_still_work(self):
        out = _run(
            "import app; "
            "print(app.fyp_api('catalog')['ok'], "
            "app.avatar_api('catalog')['ok'])")
        self.assertEqual(out, "True True")


if __name__ == "__main__":
    unittest.main()
