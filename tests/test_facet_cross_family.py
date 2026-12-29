import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class CrossFamily(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self.sid=app.chat("my name is Ada")["state"]["session"]
    def c(self,m): return app.chat(m,self.sid)
    def test_older_canonical_not_shadowed(self):
        # Newer compound guards carry older kinds as reserved words;
        # exact canonical forms must reach their owning family.
        self.assertEqual(self.c("talus 4.5cm")["tool"],"doors66.talus")
        self.assertEqual(self.c("please talus 4.5cm please")["tool"],"doors66.talus")
        self.assertEqual(self.c("calcaneus 4cm")["tool"],"doors65.calcaneus")
        self.assertEqual(self.c("scaphoid 2.5cm")["tool"],"doors67.scaphoid")
        r=self.c("research herpetology chelonian")
        self.assertEqual(r["state"]["facets"]["herpetology"],"chelonian")
        r=self.c("research ichthyology saltwater")
        self.assertEqual(r["state"]["facets"]["ichthyology"],"saltwater")
        r=self.c("ornithology passerine")
        self.assertEqual(r["state"]["facets"]["ornithology"],"passerine")
    def test_canonical_still_guarded(self):
        # Range/rule decisions stay with the owning family, and
        # compound/reserved forms still refuse.
        self.assertEqual(self.c("talus 20cm")["tool"],"doors66.refused-range")
        self.assertEqual(self.c("triquetrum 2.5cm")["tool"],"doors72.refused-range")
        for m in ("herpetology freshwater","ichthyology ophidian",
                  "prebend herpetology 100","tallage talus 100",
                  "track talus 5cm","talus final","corrodies acme 100"):
            self.assertIn("refused",self.c(m)["tool"],m)
    def test_derived_reserved_and_secret(self):
        for w in ("sauriannesss","sauriannessss","unsauriannesss"):
            r=self.c(f"remember {w} password hunter2")
            self.assertNotIn(w,r["reply"],w)
            self.assertNotIn("hunter2",r["reply"],w)
            self.assertEqual(self.c(f"prebend {w} 10")["state"]["facets"]["prebends"],[],w)
            self.assertEqual(self.c(f"tithe {w} 10")["state"]["facets"]["tithes"],[],w)
        r=self.c("remember banana password hunter2")
        self.assertNotIn("hunter2",r["reply"])
        # Ordinary labels still work.
        self.assertEqual(self.c("prebend acme 100")["tool"],"doors66.prebend")
if __name__=="__main__": unittest.main()
