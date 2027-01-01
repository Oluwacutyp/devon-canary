import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix159.json"))
os.environ["DEVON_MOCK"] = "1"
sys.path.insert(0, str(ROOT))
import app
SURF=("workspaces","repository","deployment","hosting","changelog","roadmap","support","feedback","drafts","archive","agents","tools")
class Fix159(unittest.TestCase):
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
            self.assertIn("Refresh audit (fix159",t,p)
            self.assertIn("a6e056f779ddbc6b0db26994f83b1fba8b017f04",t,p)
            self.assertIn("662 entries, 591",t,p)
            self.assertIn("556 pass / 4 fail / 30 zero",t,p)
            self.assertIn("225 commits ahead",t,p)
            self.assertIn("`submit_allowed: false`,\n`live: false` unchanged; nothing posted or submitted.",t,p)
    def test_suffixed(self):
        for q in ("workspaces please","tools please"):
            self.assertEqual(app.chat(q).get("tool"),"fallback",q)
        self.assertEqual(app.chat("home").get("tool"),"home.show")
if __name__=="__main__": unittest.main()
