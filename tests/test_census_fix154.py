import ast, collections, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
class Fix154(unittest.TestCase):
    def test_singleton_use_count_current(self):
        tree = ast.parse((ROOT / "app.py").read_text())
        uses = collections.Counter(
            n.id for n in ast.walk(tree)
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
            and n.id in ("_N", "_F"))
        # fix154 census: +3 _N sites in fix147-153 layers since
        # fix138 pin 471; _F unchanged 52.
        self.assertEqual(uses["_N"], 474)
        self.assertEqual(uses["_F"], 52)
if __name__ == "__main__":
    unittest.main()
