"""fix82 seed: huge-field timing. v94 copy-forward above fix57
bound; persona/queue bounds lost (trait 5k=49s at fix81 head,
action 500 notes refused after 30s). Huge inputs bounded,
secret past bound never emitted/refused, small exact."""
import json, os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import avatar
def distinct(n): return ["lorem ipsum dolor sit amet "*70+" "*i for i in range(n)]
class HugeFieldFix82(unittest.TestCase):
    def test_persona_huge_bounded(self):
        t=time.time(); r=avatar.persona_spec("Mimi",["x"*3000]); self.assertIn("xxx",json.dumps(r))
        self.assertLess(time.time()-t,2.0)
        t=time.time(); r=avatar.persona_spec("Mimi",["x"*1000000]*50)
        self.assertLess(time.time()-t,8.0)
        r=avatar.persona_spec("Mimi",["x"*5000+" password: hunter2","kind"])
        self.assertNotIn("hunter2",json.dumps(r))
    def test_queue_huge_bounded(self):
        t=time.time()
        q=avatar.audience_queue([{"user":"x"*100000,"text":"hi"}]*60); self.assertIn("xxx",json.dumps(q))
        self.assertLess(time.time()-t,4.0)
        q=avatar.audience_queue([{"user":"a","text":"x"*5000+" password: hunter2"}])
        self.assertNotIn("hunter2",json.dumps(q))
        q=avatar.audience_queue([{"user":"alice","text":"hi!","priority":1},
            {"user":"bob","text":"password: hunter2","priority":9}],limit=5)
        self.assertEqual(q["queue"][0]["user"],"alice")
        self.assertNotIn("hunter2",json.dumps(q))
    def test_action_huge_bounded(self):
        t=time.time(); r=avatar.avatar_action("status",{"note":distinct(500)})
        self.assertIsInstance(r,dict); self.assertLess(time.time()-t,15)
        for payload in ({"note":distinct(499)+["password is FakeSecret99!"]},
                        {"note":distinct(200)+["sk-"+"A"*24]}):
            t=time.time()
            with self.assertRaises(ValueError):
                avatar.avatar_action("status",payload)
            self.assertLess(time.time()-t,15)
    def test_small_exact(self):
        p=avatar.persona_spec("Mimi",["kind","funny"])
        self.assertEqual(p["name"],"Mimi"); self.assertEqual(p["traits"],["kind","funny"])
        r=avatar.avatar_action("status",{"username":"alice"})
        self.assertIsInstance(r,dict)
if __name__=="__main__": unittest.main()
