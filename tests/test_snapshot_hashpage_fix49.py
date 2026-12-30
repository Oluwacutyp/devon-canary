"""fix49 seed: organ snapshots truthful + drift-guarded, hash nav pin
matches the merged single renderer.

Snapshot drift recurred after fix40 (avatar v55->v56, glassfx
v60->v63, jianghu v65->v66, motion v123->v128 landed without
refreshing app.py literals), so health/status lied again. The guard
parses organ sources textually (no heavy organ imports) via
tools/check_organ_snapshots.py --check, mirroring the Pages mirror
check, so the next bump fails loudly instead of silently.

hash_page pin: `const _showPage=showPage` was the old constitution
wrapper; mainnav3 merged constitution+seamless+route wrappers into
the single renderer `const _renderPane=showPage` +
`showPage=function(name,fromHash)`. Pin the merged form.
"""
import importlib.util
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_tool():
    path = os.path.join(ROOT, "tools", "check_organ_snapshots.py")
    spec = importlib.util.spec_from_file_location("check_organ_snapshots",
                                                  path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SnapshotHashpageFix49(unittest.TestCase):
    def test_organ_snapshots_no_drift(self):
        tool = _load_tool()
        import pathlib
        self.assertEqual(tool.drift(pathlib.Path(ROOT)), [])

    def test_hash_nav_single_renderer_pin(self):
        with open(os.path.join(ROOT, "app.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn("const _renderPane=showPage", src)
        self.assertIn("showPage=function(name,fromHash)", src)
        self.assertNotIn("const _showPage=showPage", src)


if __name__ == "__main__":
    unittest.main()
