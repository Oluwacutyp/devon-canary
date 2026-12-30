import os,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_OWNER_KEY"]="test-owner-key"
ROOT=os.path.join(os.path.dirname(__file__),"..")
sys.path.insert(0,ROOT)
import app
class Timeout90Fix61(unittest.TestCase):
    def setUp(self):
        self._old=app.HOME_FILE; app.HOME_FILE=tempfile.mktemp(suffix=".json")
        app._HOME_PARSE_CACHE[0]=None; app._HOME_TOP_CACHE[0]=None; app._HOME_LAST_WRITE[0]=None
    def tearDown(self):
        for p in (app.HOME_FILE,app.HOME_FILE+".bak"):
            if os.path.exists(p): os.remove(p)
        app.HOME_FILE=self._old
        app._HOME_PARSE_CACHE[0]=None; app._HOME_TOP_CACHE[0]=None; app._HOME_LAST_WRITE[0]=None
    def test_no_quadratic_lower_sweep_at_import(self):
        src=open(os.path.join(ROOT,"app.py"),encoding="utf-8").read()
        self.assertNotIn("_nk.lower()==_k.lower()",src)
    def test_collision_invariant_and_samples(self):
        tc={k.lower() for k,v in app._TIME_CITIES.items() if '/' in str(v)}
        self.assertEqual([k for k in app._NAMED_FIXED if k.lower() in tc],[])
        self.assertEqual([k for k in app._TZ_ABBREV if k.lower() in tc],[])
        self.assertEqual(app._valid_tz("lagos"),"Africa/Lagos")
        self.assertEqual(app._valid_tz("EST"),"UTC-05:00")
        self.assertEqual(app._valid_tz("cambridge, england"),"Europe/London")
    def test_adaptive_cache_dense_string_sparse_dict(self):
        # fix62: adaptive payload-string cache superseded by lazy
        # copy-on-write home; cache is always a pristine dict and
        # isolation below is unchanged (stale pin refreshed, named).
        dense={"scopes":{f"g{i}":{"chat":[{"you":"hi","devon":"yo","t":"x"} for _ in range(10)],
                                   "facts":[{"text":"f"}]*5} for i in range(300)}}
        app.save_home(dense)
        self.assertIsInstance(app._HOME_PARSE_CACHE[1],dict)
        self.assertIsInstance(app.load_home(),app._LazyHome)
        d=app.load_home(); d["scopes"]["g0"]["chat"].append({"you":"mut"})
        self.assertEqual(len(app.load_home()["scopes"]["g0"]["chat"]),10)
        sparse={"scopes":{f"s{i}":{"chat":[{"you":"x"*2000,"devon":"y"*2000}]} for i in range(30)}}
        app.save_home(sparse)
        self.assertIsInstance(app._HOME_PARSE_CACHE[1],dict)
        d=app.load_home(); d["scopes"]["s0"]["chat"][0]["you"]="mut"
        self.assertNotEqual(app.load_home()["scopes"]["s0"]["chat"][0]["you"],"mut")
    def test_and_names_cache_and_multi_place(self):
        out=app.chat("what time is it in Lagos and New York",tz="Africa/Lagos")
        self.assertEqual(out["tool"],"time")
        self.assertIn("Africa/Lagos",out["reply"]); self.assertIn("America/New_York",out["reply"])
        fresh=sorted((k for k in app._TIME_CITIES if " and " in k or " & " in k),key=len,reverse=True)
        self.assertEqual(app._AND_NAMES61[1],fresh)
    def test_avatar_guard_diffs_precomputed_and_memoized(self):
        import avatar
        for n in range(66,79):
            for kind in ("ALIVE","ENC"):
                cur=getattr(avatar,f"_V{n}_{kind}"); prev=getattr(avatar,f"_V{n-1}_{kind}")
                self.assertEqual(avatar._F61_DIFF[(n,kind)],cur-prev)
        self.assertFalse(avatar._f60_new("hello world streamer persona"))
        self.assertFalse(avatar._f61_new("hello world streamer persona"))
        self.assertFalse(avatar._f57_v66new("hello world streamer persona"))
        self.assertEqual(avatar._f60_new("hello world streamer persona"),
                         avatar._f60_new("hello world streamer persona"))
if __name__=="__main__": unittest.main()
