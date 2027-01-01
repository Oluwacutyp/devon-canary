import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix163.json"))
os.environ["DEVON_MOCK"] = "1"
sys.path.insert(0, str(ROOT))
import app
SURF=("invoices","payments","subscriptions","plans","usage","quotas","limits","logs","metrics","traces","audits","endpoints")
class Fix163(unittest.TestCase):
    def test_nav(self):
        for s in SURF:
            for q in (s,"show "+s,"open "+s,s+" status"):
                r=app.chat(q); self.assertEqual(r.get("tool"),s+".show",q)
                self.assertIn("partial",str(r.get("reply")).lower(),q)
                self.assertIn("live=false",str(r.get("reply")),q)
                self.assertTrue((r.get("state") or {}).get("session"),q)
    def test_suffixed(self):
        for q in ("invoices please","billing please"):
            self.assertEqual(app.chat(q).get("tool"),"fallback",q)
        self.assertEqual(app.chat("servers").get("tool"),"servers.show")
        self.assertEqual(app.chat("home").get("tool"),"home.show")
    def test_packet_audit(self):
        for p in ("SUBMISSION-PACKET.md","docs/SUBMISSION-PACKET.md"):
            t=(ROOT/p).read_text()
            self.assertIn("Refresh audit (fix163",t)
            self.assertIn("bdd0dea565de5cbc0d8889ad23d582a7618cce0f",t)
            self.assertIn("229 commits ahead",t)
            self.assertIn("<FILL:",t)
            self.assertIn("`submit_allowed: false`, `live: false` unchanged; nothing posted or submitted.",t)
if __name__== "__main__": unittest.main()
