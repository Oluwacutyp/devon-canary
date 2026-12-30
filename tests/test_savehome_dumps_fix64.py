import json,os,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_OWNER_KEY"]="test-owner-key"
ROOT=os.path.join(os.path.dirname(__file__),"..")
sys.path.insert(0,ROOT)
import app
def _dense(n=300):
    return {"scopes":{f"guest:g{i}":{"chat":[{"you":"hi there","devon":"yo friend","t":"x"} for _ in range(10)],
                                      "facts":[{"text":"f"}]*5,"n":[i]} for i in range(n)},
            "accounts":{"a1":{"scope":"owner","username":"ada"}},
            "blob":{"x":"y"*5000},
            "legacy_sig_migrated":{"h1":1}}
class SaveHomeDumpsFix64(unittest.TestCase):
    def setUp(self):
        self._old=app.HOME_FILE; app.HOME_FILE=tempfile.mktemp(suffix=".json")
        app._HOME_PARSE_CACHE[0]=None; app._HOME_TOP_CACHE[0]=None; app._HOME_LAST_WRITE[0]=None
        if hasattr(app,"_HOME_FRAG_CACHE"): app._HOME_FRAG_CACHE.clear()
    def tearDown(self):
        for p in (app.HOME_FILE,app.HOME_FILE+".bak",app.HOME_FILE+".keylock"):
            if os.path.exists(p): os.remove(p)
        for suf in (".sunset",):
            p=app.HOME_FILE+suf
            if os.path.exists(p): os.remove(p)
        app.HOME_FILE=self._old
        app._HOME_PARSE_CACHE[0]=None; app._HOME_TOP_CACHE[0]=None; app._HOME_LAST_WRITE[0]=None
        if hasattr(app,"_HOME_FRAG_CACHE"): app._HOME_FRAG_CACHE.clear()
    def _file(self):
        with open(app.HOME_FILE,encoding="utf-8") as f: return f.read()
    def test_untouched_scopes_not_reserialized(self):
        # fix64 structural: saving after touching ONE scope must not
        # re-run json.dumps over every untouched scope/top value
        # (was whole-home dumps ~22s of the greeting file). Count
        # chars returned by json.dumps during the save.
        app.save_home(_dense())
        payload_len=len(self._file())
        d=app.load_home()
        d["scopes"]["guest:g0"]["chat"].append({"you":"one more"})
        real=json.dumps; counted=[0]
        def counting(*a,**kw):
            r=real(*a,**kw); counted[0]+=len(r); return r
        json.dumps=counting
        try: app.save_home(d)
        finally: json.dumps=real
        self.assertLess(counted[0],payload_len//4,
                        f"dumped {counted[0]} chars for {payload_len} payload")
        self.assertEqual(d["scopes"]._mat,{"guest:g0"})
    def test_byte_identical_to_whole_dumps(self):
        home=_dense(20)
        home["scopes"]["guest:g3"]={"uni":"héllo \"q\" \\ \n\t\x01","f":[1.5,-0.0,1e20],"b":True,"z":None}
        home["zeta"]={"order":[3,2,1]}
        app.save_home(home)
        before=json.loads(self._file())
        d=app.load_home()
        d["scopes"]["guest:g0"]["chat"].append({"you":"héllo"})
        del d["scopes"]["guest:g1"]
        d["scopes"]["guest:new"]={"n":[0]}
        app.save_home(d)
        expected=before
        expected["scopes"]["guest:g0"]["chat"].append({"you":"héllo"})
        del expected["scopes"]["guest:g1"]
        expected["scopes"]["guest:new"]={"n":[0]}
        self.assertEqual(self._file(),json.dumps(
            expected,ensure_ascii=False,separators=(",",":")))
    def test_mutation_invalidation_paths(self):
        app.save_home(_dense(20))
        # nested mutation in touched scope + top-level nested
        d=app.load_home()
        d["scopes"]["guest:g2"]["n"].append(99)
        d["accounts"]["a1"]["username"]="mut"
        app.save_home(d)
        d2=app.load_home()
        self.assertEqual(d2["scopes"]["guest:g2"]["n"],[2,99])
        self.assertEqual(d2["accounts"]["a1"]["username"],"mut")
        # post-save mutation of same object, save same home again:
        # no stale fragment for the touched scope
        d["scopes"]["guest:g2"]["n"].append(100)
        app.save_home(d)
        self.assertEqual(app.load_home()["scopes"]["guest:g2"]["n"],[2,99,100])
        # delete then re-add same scope key with new content
        d=app.load_home(); del d["scopes"]["guest:g3"]; app.save_home(d)
        d=app.load_home(); d["scopes"]["guest:g3"]={"n":[-1]}; app.save_home(d)
        self.assertEqual(app.load_home()["scopes"]["guest:g3"],{"n":[-1]})
        # peer write changes an untouched scope: stat invalidation,
        # fragment must not resurrect the old content
        peer=json.loads(self._file())
        peer["scopes"]["guest:g4"]={"n":[444],"pad":"p"*100}
        with open(app.HOME_FILE,"w",encoding="utf-8") as f: json.dump(peer,f)
        d=app.load_home()
        d["scopes"]["guest:g5"]["n"].append(5)
        app.save_home(d)
        after=app.load_home()
        self.assertEqual(after["scopes"]["guest:g4"],{"n":[444],"pad":"p"*100})
        self.assertEqual(after["scopes"]["guest:g5"]["n"],[5,5])
    def test_tuple_and_nonstring_key_fallbacks(self):
        # tuple top value is handed out unmaterialized by _LazyHome;
        # in-place mutation inside it must still persist (no
        # identity-fragment reuse for tuples)
        app.save_home({"scopes":{"guest:a":{"n":[1]}},"tup":({"n":[1]},)})
        d=app.load_home()
        d["tup"][0]["n"].append(2)
        app.save_home(d)
        self.assertEqual(json.loads(self._file())["tup"],[{"n":[1,2]}])
        # non-string keys: whole-dumps fallback keeps json key
        # conversion semantics
        app.save_home({"scopes":{7:{"n":[1]}},3:"x"})
        got=json.loads(self._file())
        self.assertEqual(got["scopes"]["7"],{"n":[1]}); self.assertEqual(got["3"],"x")
        # snapshot cache keeps int keys (pre-existing); force disk parse
        app._HOME_PARSE_CACHE[0]=None; app._HOME_TOP_CACHE[0]=None
        d=app.load_home(); d["scopes"]["7"]["n"].append(2); app.save_home(d)
        self.assertEqual(json.loads(self._file())["scopes"]["7"],{"n":[1,2]})
    def test_nonserializable_touched_raises_file_unchanged(self):
        app.save_home(_dense(20))
        before=self._file()
        d=app.load_home(); d["scopes"]["guest:g0"]={"bad":{1,2}}
        with self.assertRaises(TypeError): app.save_home(d)
        self.assertEqual(self._file(),before)
    def test_plain_dict_save_then_lazy_reuse_isolation(self):
        home=_dense(20); app.save_home(home)
        home["scopes"]["guest:g0"]["n"].append(77)  # caller mutates plain
        app.save_home(home)  # plain save must see it (no reuse)
        self.assertEqual(app.load_home()["scopes"]["guest:g0"]["n"],[0,77])
        d=app.load_home()
        d["scopes"]["guest:g1"]["n"].append(78)
        app.save_home(d)
        d["scopes"]["guest:g1"]["n"].append(79)  # post-save, unsaved
        after=app.load_home()
        self.assertEqual(after["scopes"]["guest:g1"]["n"],[1,78])
        self.assertEqual(after["scopes"]["guest:g0"]["n"],[0,77])
if __name__=="__main__": unittest.main()
