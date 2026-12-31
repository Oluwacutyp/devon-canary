import collections,copy,os,pathlib,sys,tempfile,time,unittest
os.environ["DEVON_MOCK"]="1";os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
ROOT=pathlib.Path(__file__).resolve().parents[1]
class CensusFix124(unittest.TestCase):
    def test_plain_copy_exact_semantics(self):
        shared=[1,{"x":2}]
        src={"a":shared,"b":shared,"t":(1,[2]),1:"intkey","s":{1,2}}
        out=app._plain_copy(src)
        self.assertEqual(out,src)
        self.assertIsNot(out["a"],shared)
        out["a"].append(99)
        self.assertEqual(shared,[1,{"x":2}])  # original isolated
        self.assertIs(out["a"],out["b"])  # aliasing faithful (fix124)
        self.assertIsInstance(out["t"],tuple)
        od=collections.OrderedDict(a=[1])
        out2=app._plain_copy({"od":od})
        self.assertIsInstance(out2["od"],collections.OrderedDict)
        self.assertIsNot(out2["od"]["a"],od["a"])
    def test_plain_copy_fast(self):
        sid=app.chat("my name is Ada")["state"]["session"]
        for m in ("emolument acme 4000","task buy milk","hello"): app.chat(m,sid)
        st=app.chat("hello",sid)["state"]
        big={"chats":[copy.deepcopy(st) for _ in range(20)],"x":copy.deepcopy(st)}
        t=time.time()
        for _ in range(200): r=app._plain_copy(big)
        self.assertEqual(r,big)
        self.assertLess(time.time()-t,4.0)
    def test_packet_refresh_fix124(self):
        packet=(ROOT/"docs/SUBMISSION-PACKET.md").read_text()
        self.assertIn("Refresh audit (fix124",packet)
        self.assertIn("193 commits ahead",packet)
        self.assertIn("submit_allowed: false",packet)
        self.assertIn("live: false",packet)
        self.assertIn("<FILL:exact-landed-main-full-40>",packet)
        for bad in ("live-proven at","has been submitted"):
            self.assertNotIn(bad,packet)
if __name__=="__main__": unittest.main()
