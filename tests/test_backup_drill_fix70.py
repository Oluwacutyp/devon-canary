import glob,hashlib,json,os,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_OWNER_KEY"]="test-owner-key"
ROOT=os.path.join(os.path.dirname(__file__),"..")
sys.path.insert(0,ROOT)
import app
def _dense(n=300):
    return {"scopes":{f"guest:g{i}":{"chat":[{"you":"hi there","devon":"yo friend","t":"x"} for _ in range(10)],
                                      "facts":[{"text":"f"}]*5,"n":[i]} for i in range(n)},
            "accounts":{"a1":{"scope":"owner","username":"ada"}},
            "blob":{"x":"y"*5000}}
class BackupDrillFix70(unittest.TestCase):
    def setUp(self):
        self._old=app.HOME_FILE
        self._dir=tempfile.mkdtemp()
        app.HOME_FILE=os.path.join(self._dir,"home.json")
        app._HOME_PARSE_CACHE[0]=None; app._HOME_TOP_CACHE[0]=None; app._HOME_LAST_WRITE[0]=None
        if hasattr(app,"_HOME_FRAG_CACHE"): app._HOME_FRAG_CACHE.clear()
    def tearDown(self):
        app.HOME_FILE=self._old
        app._HOME_PARSE_CACHE[0]=None; app._HOME_TOP_CACHE[0]=None; app._HOME_LAST_WRITE[0]=None
        if hasattr(app,"_HOME_FRAG_CACHE"): app._HOME_FRAG_CACHE.clear()
    def _file(self,p=None):
        with open(p or app.HOME_FILE,encoding="utf-8") as f: return f.read()
    def test_drill_fragment_reuse_compact_no_leftover(self):
        # fix70: drill must reuse fix64 fragments (not whole-home
        # dumps with default separators) and leave nothing behind
        app.save_home(_dense())
        payload=self._file()
        real=json.dumps; counted=[0]
        def counting(*a,**kw):
            r=real(*a,**kw); counted[0]+=len(r); return r
        json.dumps=counting
        try: out=app.backup_drill()
        finally: json.dumps=real
        self.assertTrue(out["ok"]); self.assertEqual(out["restored_scopes"],300)
        self.assertEqual(out["bytes"],len(payload.encode()))
        self.assertEqual(out["sha256"],hashlib.sha256(payload.encode()).hexdigest()[:16])
        self.assertLess(counted[0],len(payload)//4,
                        f"dumped {counted[0]} chars for {len(payload)} payload")
        self.assertEqual(glob.glob(app.HOME_FILE+".drill*"),[])
        self.assertNotIn("ada",repr(out))
    def test_drill_planted_symlink_victim_intact(self):
        # fix70: pre-planted .drill symlink must not redirect the
        # full-home write onto a victim file (save_home tmp is
        # O_EXCL/O_NOFOLLOW; drill was O_TRUNC following links)
        app.save_home(_dense(5))
        victim=os.path.join(self._dir,"victim.txt")
        with open(victim,"w") as f: f.write("keep me")
        os.symlink(victim,app.HOME_FILE+".drill")
        out=app.backup_drill()
        self.assertTrue(out["ok"])
        self.assertEqual(self._file(victim),"keep me")
    def test_drill_write_failure_no_leftover(self):
        # fix70: fsync/write failure must not leave a full-home
        # .drill file on disk (cleanup wrapped only the read)
        app.save_home(_dense(5))
        real=os.fsync
        def boom(fd): raise OSError("fsync boom")
        os.fsync=boom
        try:
            with self.assertRaises(OSError): app.backup_drill()
        finally: os.fsync=real
        self.assertEqual(glob.glob(app.HOME_FILE+".drill*"),[])
    def test_save_bak_window_target_never_missing(self):
        # fix70: .bak rotation moved target away before tmp landed;
        # failure/crash in between left NO primary, and load_home
        # refuses .bak resurrection for a missing primary (deleted-
        # home rule) — whole home lost. Target must survive.
        app.save_home(_dense(5)); before=self._file()
        d=app.load_home(); d["blob"]={"x":"changed"}
        real=os.replace
        def flaky(src,dst):
            if ".tmp" in os.path.basename(src) and dst==os.path.realpath(app.HOME_FILE):
                raise OSError("replace boom")
            return real(src,dst)
        os.replace=flaky
        try:
            with self.assertRaises(OSError): app.save_home(d)
        finally: os.replace=real
        self.assertTrue(os.path.exists(app.HOME_FILE))
        self.assertEqual(self._file(),before)
        self.assertEqual(app.load_home()["blob"]["x"],"y"*5000)
    def test_save_bak_is_previous_and_link_fallback(self):
        app.save_home(_dense(5)); before=self._file()
        d=app.load_home(); d["blob"]={"x":"v2"}; app.save_home(d)
        self.assertEqual(self._file(app.HOME_FILE+".bak"),before)
        self.assertEqual(json.loads(self._file())["blob"],{"x":"v2"})
        self.assertNotEqual(os.stat(app.HOME_FILE).st_ino,
                            os.stat(app.HOME_FILE+".bak").st_ino)
        # hardlink unavailable (some FS): copy fallback, same result
        before2=self._file()
        d=app.load_home(); d["blob"]={"x":"v3"}
        real=os.link
        def nolink(a,b): raise OSError("no hardlinks")
        os.link=nolink
        try: app.save_home(d)
        finally: os.link=real
        self.assertEqual(self._file(app.HOME_FILE+".bak"),before2)
        self.assertEqual(json.loads(self._file())["blob"],{"x":"v3"})
    def test_drill_empty_and_corrupt_home(self):
        out=app.backup_drill()  # no home file yet
        self.assertTrue(out["ok"]); self.assertEqual(out["restored_scopes"],0)
        with open(app.HOME_FILE,"w") as f: f.write("{corrupt")
        app._HOME_PARSE_CACHE[0]=None; app._HOME_TOP_CACHE[0]=None
        out=app.backup_drill()
        self.assertTrue(out["ok"])
        self.assertEqual(glob.glob(app.HOME_FILE+".drill*"),[])
if __name__=="__main__": unittest.main()
