import json, os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Hotpath2(unittest.TestCase):
    def test_plain_copy_isolation_and_types(self):
        src={"a":[1,{"b":2}],"t":(3,[4]),"s":{5},"n":None,"f":1.5}
        out=app._plain_copy(src)
        self.assertEqual(out,src); self.assertIsInstance(out["t"],tuple)
        out["a"][1]["b"]=99; out["t"][1][0]=99; out["s"].add(6)
        self.assertEqual(src["a"][1]["b"],2); self.assertEqual(src["t"][1][0],4)
        self.assertEqual(src["s"],{5})
    def test_load_home_cache_isolation_and_invalidation(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        app._HOME_PARSE_CACHE[0]=None; app._HOME_PARSE_CACHE[1]=None
        sid=app.chat("my name is Ada")["state"]["session"]
        h1=app.load_home(); self.assertIsNotNone(app._HOME_PARSE_CACHE[0])
        scope=list(h1["scopes"])[0]
        h1["scopes"][scope]["identity"]={"name":"Hacked"}
        h1["scopes"]["evil"]={}
        h2=app.load_home()
        self.assertNotIn("evil",h2["scopes"])
        self.assertEqual(h2["scopes"][scope]["identity"].get("name"),"Ada")
        # External (peer-process) write must invalidate the parse cache.
        h2["scopes"][scope]["identity"]={"name":"Grace Hopper"}
        with open(app.HOME_FILE,"w",encoding="utf-8") as f:
            f.write(json.dumps(h2))
        h3=app.load_home()
        self.assertEqual(h3["scopes"][scope]["identity"].get("name"),
                         "Grace Hopper")
        # chat still runs on the externally-written home (identity may
        # be re-derived from facts, so assert on load, not chat state)
        self.assertIn("state",app.chat("hello",sid))
    def test_clean_reply_cache_equivalence(self):
        for t in ("hello", 'hi {"tool":"x","receipt":"y"} there',
                  "tool: secret\nreal line", "", None, 42):
            self.assertEqual(app.clean_reply(t),
                             app._clean_reply_uncached(t),repr(t))
        big="x "*6000
        self.assertEqual(app.clean_reply(big),app._clean_reply_uncached(big))
        self.assertNotIn(big,app._CLEAN_REPLY_CACHE)
        self.assertLessEqual(len(app._CLEAN_REPLY_CACHE),512)
    def test_chat_merge_still_works(self):
        sid=app.chat("my name is Ada")["state"]["session"]
        self.assertEqual(app.chat("tallage acme 100",sid)["tool"],
                         "doors73.tallage")
        self.assertIn("refused",app.chat("tallage quitrent 100",sid)["tool"])
        st=app.personal_state(sid)
        self.assertIn("telegram",st); self.assertIn("rev",st)
if __name__=="__main__": unittest.main()
