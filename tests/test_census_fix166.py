import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix166.json"))
os.environ["DEVON_MOCK"] = "1"
sys.path.insert(0, str(ROOT))
import app
SURF=("expenses","income","taxes","orders","products","customers","tickets","comments","messages","calls","meetings","habits")
class Fix166(unittest.TestCase):
    def test_nav(self):
        for s in SURF:
            for q in (s,"show "+s,"open "+s,s+" status"):
                r=app.chat(q); self.assertEqual(r.get("tool"),s+".show",q)
                self.assertIn("partial",str(r.get("reply")).lower(),q)
                self.assertIn("live=false",str(r.get("reply")),q)
                self.assertTrue((r.get("state") or {}).get("session"),q)
    def test_suffixed(self):
        for q in ("expenses please","billing please"):
            self.assertEqual(app.chat(q).get("tool"),"fallback",q)
        self.assertEqual(app.chat("images").get("tool"),"images.show")
        self.assertEqual(app.chat("home").get("tool"),"home.show")
    def test_honest(self):
        r=app.chat("billing")
        self.assertEqual(r.get("tool"),"fallback")
        r=app.chat("income")
        self.assertNotIn("balance is",str(r.get("reply")).lower())
if __name__== "__main__": unittest.main()
