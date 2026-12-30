import os,sys,tempfile,time,unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_OWNER_KEY"]="test-owner-key"
sys.path.insert(0,os.path.join(os.path.dirname(__file__),".."))
import app
class SweepFix60(unittest.TestCase):
    def setUp(self):
        self._old=app.HOME_FILE; app.HOME_FILE=tempfile.mktemp(suffix=".json")
        app._HOME_PARSE_CACHE[0]=None; app._HOME_TOP_CACHE[0]=None; app._HOME_LAST_WRITE[0]=None
    def tearDown(self):
        for p in (app.HOME_FILE,app.HOME_FILE+".bak"):
            if os.path.exists(p): os.remove(p)
        app.HOME_FILE=self._old
        app._HOME_PARSE_CACHE[0]=None; app._HOME_TOP_CACHE[0]=None; app._HOME_LAST_WRITE[0]=None
    def test_save_cache_is_dict_not_payload_string(self):
        app.save_home({"scopes":{"a":{"chat":[{"you":"hi","devon":"yo"}]}}})
        self.assertIsInstance(app._HOME_PARSE_CACHE[1],dict)
    def test_load_mutation_isolation_after_save(self):
        app.save_home({"scopes":{"a":{"n":[1,2]}}})
        d=app.load_home(); d["scopes"]["a"]["n"].append(99); d["scopes"]["b"]={}
        d2=app.load_home()
        self.assertEqual(d2["scopes"]["a"]["n"],[1,2]); self.assertNotIn("b",d2["scopes"])
    def test_repeated_loads_fast(self):
        big={"scopes":{f"s{i}":{"chat":[{"you":"x"*200,"devon":"y"*200} for _ in range(20)]} for i in range(50)}}
        app.save_home(big); t=time.time()
        for _ in range(50): app.load_home()
        self.assertLess(time.time()-t,5.0)
    def test_fix59_reply_ping_routing_pins(self):
        self.assertIn("replyPing(d.reply,_idemChat)",app.HTML)
        self.assertIn("_goReplyChat(chatId)",app.HTML)
        self.assertIn("else pinChat();_restoreTurnNodes(st)}",app.HTML)
if __name__=="__main__": unittest.main()
