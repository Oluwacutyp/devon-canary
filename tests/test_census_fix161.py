import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix161.json"))
os.environ["DEVON_MOCK"] = "1"
sys.path.insert(0, str(ROOT))
import app
SURF=("workflows","automations","integrations","connectors","plugins","extensions","widgets","webhooks","pipelines","builds","releases","snapshots")
class Fix161(unittest.TestCase):
    def test_nav(self):
        for s in SURF:
            for q in (s,"show "+s,"open "+s,s+" status"):
                r=app.chat(q); self.assertEqual(r.get("tool"),s+".show",q)
                self.assertIn("partial",str(r.get("reply")).lower(),q)
                self.assertIn("live=false",str(r.get("reply")),q)
                self.assertTrue((r.get("state") or {}).get("session"),q)
    def test_packet_audit(self):
        for p in ("SUBMISSION-PACKET.md","docs/SUBMISSION-PACKET.md"):
            t=(ROOT/p).read_text()
            self.assertIn("Refresh audit (fix161",t,p)
            self.assertIn("cd280d6dc0bf06d2aa7f9e5dcd937fb0cc9af4a5",t,p)
            self.assertIn("558 pass / 4 fail / 30 zero",t,p)
            self.assertIn("227 commits ahead",t,p)
    def test_suffixed(self):
        for q in ("workflows please","connectors please"):
            self.assertEqual(app.chat(q).get("tool"),"fallback",q)
        self.assertEqual(app.chat("home").get("tool"),"home.show")
if __name__== "__main__": unittest.main()
