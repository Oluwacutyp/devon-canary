import json, os, secrets, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class SaveHomeHotpath(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.mkdtemp(); self.old=app.HOME_FILE
        app.HOME_FILE=os.path.join(self.dir,"home.json")
        app._HOME_PARSE_CACHE[0]=None; app._HOME_PARSE_CACHE[1]=None
        app._HOME_LAST_WRITE[0]=None; app._SUNSET_SEEN.clear()
        app._SUNSET_RECORD_CACHE.clear(); app._SUNSET_PATHS_CACHE.clear()
        self.key=secrets.token_hex(32)
    def tearDown(self):
        for p in app._sunset_paths(self.key):
            try: os.unlink(p)
            except OSError: pass
        app.HOME_FILE=self.old
    def home(self,**kw):
        d={"scopes":{"s":{"identity":{"name":"Ada"}}},"home_key":self.key}
        d.update(kw); return d
    def test_record_cache_and_deletion_repair(self):
        app.save_home(self.home(legacy_sig_sunset=1))
        paths=[p for p in app._sunset_paths(self.key) if os.path.exists(p)]
        self.assertGreaterEqual(len(paths),2)
        calls=[]; orig=app._record_sunset_uncached
        app._record_sunset_uncached=lambda k=None:(calls.append(k),orig(k))[1]
        try:
            app.save_home(self.home(legacy_sig_sunset=1,n=1))
            self.assertEqual(calls,[])  # quorum cache: no rewrite
            for p in paths: os.unlink(p)
            app.save_home(self.home(legacy_sig_sunset=1,n=2))
            self.assertEqual(len(calls),1)  # deletion forces re-record
            self.assertTrue(all(os.path.exists(p) for p in paths))
        finally: app._record_sunset_uncached=orig
    def test_sidecar_positive_cached_negative_not(self):
        self.assertFalse(app._sunset_sidecar(self.key))
        app.save_home(self.home(legacy_sig_sunset=1))
        self.assertTrue(app._sunset_sidecar(self.key))  # peer/new marker seen
        for p in app._sunset_paths(self.key):
            try: os.unlink(p)
            except OSError: pass
        self.assertTrue(app._sunset_sidecar(self.key))  # monotonic fact
    def test_identical_save_skip_and_external_write(self):
        app.save_home(self.home())
        ino=os.stat(app.HOME_FILE).st_ino
        app.save_home(self.home())
        self.assertEqual(os.stat(app.HOME_FILE).st_ino,ino)  # skipped
        app.save_home(self.home(n=1))
        self.assertNotEqual(os.stat(app.HOME_FILE).st_ino,ino)
        # External write, then identical-to-last payload must rewrite.
        with open(app.HOME_FILE,"w") as f: f.write(json.dumps(self.home(n=99)))
        app.save_home(self.home(n=1))
        self.assertEqual(app.load_home().get("n"),1)
    def test_payload_parse_cache_isolation(self):
        app.save_home(self.home())
        h1=app.load_home(); h1["scopes"]["evil"]={}
        h1["scopes"]["s"]["identity"]["name"]="Hacked"
        h2=app.load_home()
        self.assertNotIn("evil",h2["scopes"])
        self.assertEqual(h2["scopes"]["s"]["identity"]["name"],"Ada")
    def test_tombstone_union_via_shallow_disk(self):
        app.save_home(self.home(legacy_sig_migrated={"h1":1.0}))
        app.save_home(self.home())  # stale snapshot without tombstones
        self.assertEqual(app.load_home()["legacy_sig_migrated"],{"h1":1.0})
        app.save_home(self.home())  # cache pristine not popped/mutated
        self.assertEqual(app.load_home()["legacy_sig_migrated"],{"h1":1.0})
if __name__=="__main__": unittest.main()
