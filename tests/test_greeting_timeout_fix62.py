import json,os,sys,tempfile,time,unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_OWNER_KEY"]="test-owner-key"
ROOT=os.path.join(os.path.dirname(__file__),"..")
sys.path.insert(0,ROOT)
import app
def _dense(n=300):
    return {"scopes":{f"guest:g{i}":{"chat":[{"you":"hi there","devon":"yo friend","t":"x"} for _ in range(10)],
                                      "facts":[{"text":"f"}]*5,"n":[i]} for i in range(n)},
            "accounts":{"a1":{"scope":"owner","username":"ada"}},
            "legacy_sig_migrated":{"h1":1}}
class GreetingTimeoutFix62(unittest.TestCase):
    def setUp(self):
        self._old=app.HOME_FILE; app.HOME_FILE=tempfile.mktemp(suffix=".json")
        app._HOME_PARSE_CACHE[0]=None; app._HOME_TOP_CACHE[0]=None; app._HOME_LAST_WRITE[0]=None
    def tearDown(self):
        for p in (app.HOME_FILE,app.HOME_FILE+".bak",app.HOME_FILE+".keylock"):
            if os.path.exists(p): os.remove(p)
        app.HOME_FILE=self._old
        app._HOME_PARSE_CACHE[0]=None; app._HOME_TOP_CACHE[0]=None; app._HOME_LAST_WRITE[0]=None
    def test_load_is_lazy_no_whole_home_reparse(self):
        app.save_home(_dense())
        d=app.load_home()
        # fix62: load returns copy-on-write home; untouched scopes
        # are not re-parsed/plain-copied per load (was json.loads of
        # the whole 4.3MB home, 55s of the greeting file).
        self.assertIsInstance(d,app._LazyHome)
        self.assertIsInstance(app._HOME_PARSE_CACHE[1],dict)
        t=time.time()
        for _ in range(100): app.load_home()
        self.assertLess(time.time()-t,2.0)
        # save serializes via plain view: json C encoder must not
        # materialize every scope through dict-subclass .items()
        d=app.load_home(); app.save_home(d)
        self.assertEqual(d["scopes"]._mat,set())
    def test_scope_isolation_unsaved_and_saved(self):
        app.save_home(_dense(20))
        d=app.load_home()
        d["scopes"]["guest:g0"]["chat"].append({"you":"mut"})
        d["scopes"]["guest:g1"]["n"].append(99)
        d["accounts"]["a1"]["username"]="mut"
        d2=app.load_home()  # unsaved mutations never leak
        self.assertEqual(len(d2["scopes"]["guest:g0"]["chat"]),10)
        self.assertEqual(d2["scopes"]["guest:g1"]["n"],[1])
        self.assertEqual(d2["accounts"]["a1"]["username"],"ada")
        app.save_home(d)
        d["scopes"]["guest:g0"]["chat"].append({"you":"post-save"})
        d3=app.load_home()  # post-save mutations never leak either
        self.assertEqual(len(d3["scopes"]["guest:g0"]["chat"]),11)
        self.assertEqual(d3["accounts"]["a1"]["username"],"mut")
    def test_items_values_pop_paths_isolated(self):
        app.save_home(_dense(20))
        d=app.load_home()
        for scope,me in d["scopes"].items():  # background_tick pattern
            if scope=="guest:g2": me["n"].append(7)
        self.assertEqual(app.load_home()["scopes"]["guest:g2"]["n"],[2])
        app.save_home(d)
        self.assertEqual(app.load_home()["scopes"]["guest:g2"]["n"],[2,7])
        d=app.load_home(); popped=d["scopes"].pop("guest:g3")
        popped["n"].append(8)
        self.assertEqual(app.load_home()["scopes"]["guest:g3"]["n"],[3])
        d=app.load_home()
        for me in d["scopes"].values(): me["n"].append(9)
        self.assertEqual(app.load_home()["scopes"]["guest:g4"]["n"],[4])
    def test_delete_add_and_peer_write(self):
        app.save_home(_dense(20))
        d=app.load_home(); del d["scopes"]["guest:g0"]
        d["scopes"]["guest:new"]={"chat":[],"n":[0]}
        app.save_home(d)
        d2=app.load_home()
        self.assertNotIn("guest:g0",d2["scopes"]); self.assertIn("guest:new",d2["scopes"])
        # peer process rewrites the file: stat key must invalidate
        peer=json.loads(open(app.HOME_FILE).read())
        peer["scopes"]["guest:peer"]={"chat":[],"n":[5]}
        with open(app.HOME_FILE,"w") as f: json.dump(peer,f)
        self.assertIn("guest:peer",app.load_home()["scopes"])
    def test_equality_json_and_chat_isolation(self):
        home=_dense(30); app.save_home(home)
        d=app.load_home()
        self.assertEqual(json.loads(json.dumps(d))["scopes"]["guest:g5"]["n"],[5])
        self.assertEqual(d["scopes"]["guest:g5"]["n"],[5])
        self.assertEqual(len(d["scopes"]),30)
        out=app.chat("hello",session="fix62seed")
        self.assertIn("reply",out)
        after=app.load_home()
        self.assertEqual(after["scopes"]["guest:g5"]["n"],[5])
        self.assertEqual(len(after["scopes"]["guest:g5"]["chat"]),10)
if __name__=="__main__": unittest.main()
