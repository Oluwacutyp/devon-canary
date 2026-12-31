import os, sys, unittest, warnings
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("DEVON_MOCK", "1")
import app

class CensusFix126(unittest.TestCase):
    def test_no_invalid_escape_in_app_source(self):
        src = open(os.path.join(os.path.dirname(app.__file__), "app.py"),
                   encoding="utf-8", errors="replace").read()
        self.assertNotIn("\"'\\-", src)
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            compile(src, "app.py", "exec")
        bad = [x for x in w if "invalid escape" in str(x.message)]
        self.assertEqual(bad, [])

    def test_name_sanitiser_drops_backslash_keeps_hyphen_apostrophe(self):
        out = app._facts17({"facts": ["just call me Jo\\hn"]})
        self.assertEqual(out.get("name"), "John")
        out = app._facts17({"facts": ["just call me Mary-Jane"]})
        self.assertEqual(out.get("name"), "Mary-Jane")
        out = app._facts17({"facts": ["just call me O'Brien"]})
        self.assertEqual(out.get("name"), "O'Brien")

    def test_census_delta_files_present(self):
        tests = os.path.join(os.path.dirname(app.__file__), "tests")
        names = [n for n in os.listdir(tests)
                 if n.startswith("test_") and n.endswith(".py")]
        # 542 at fix116 census +11 added through fix125 + this seed
        self.assertGreaterEqual(len(names), 554)
        for n in ("test_census_fix116.py", "test_census_fix125.py",
                  "test_capability_real34.py"):
            self.assertIn(n, names)

if __name__ == "__main__":
    unittest.main()
