import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import avatar
USERS=["alice","bruno","carla","dario","elena","farid","greta","hassan"]
TEXTS=["hello everyone","welcome everyone","great stream tonight","thank you friends","hello friends","welcome friends","thank you everyone","great stream"]
CLEAN=[{"user":u,"text":t} for u,t in zip(USERS,TEXTS)]
class QueueSmallFix81(unittest.TestCase):
    def q(self,msgs,limit=20):
        r=avatar.audience_queue(msgs,limit=limit)
        return [(x["user"],x["text"]) for x in r["queue"]]
    def test_one_extra_benign_key_small_queue(self):
        msgs=CLEAN[:3]+[{"user":"zoe","text":"hello stream","color":"blue"}]
        self.assertEqual(self.q(msgs),list(zip(USERS,TEXTS))[:3]+[("zoe","hello stream")])
    def test_extra_on_every_row_up_to_eight(self):
        for n in (1,3,8):
            msgs=[dict(m,color="blue",meta={"a":1}) for m in CLEAN[:n]]
            self.assertEqual(self.q(msgs),list(zip(USERS,TEXTS))[:n],n)
    def test_secret_extra_still_refused_small(self):
        for extra in ({"stream_key":"s"},{"token":"abc"},{"note":"my password is hunter9secret"},{"extra":["my password is hunter9secret"]}):
            msgs=CLEAN[:2]+[dict(user="zoe",text="hello stream",**extra)]
            with self.assertRaises(ValueError,msg=repr(extra)):
                avatar.audience_queue(msgs,limit=20)
    def test_secret_text_with_extra_redacted_not_leaked(self):
        msgs=[{"user":"s0","text":"my password is hunter0secret","color":"blue"}]+CLEAN[:2]
        q=self.q(msgs)
        self.assertNotIn("hunter",str(q)); self.assertEqual(q[0],("[redacted]","[redacted]"))
        self.assertEqual(q[1:],list(zip(USERS,TEXTS))[:2])
    def test_label_taint_split_with_extra_no_leak(self):
        msgs=[{"user":"alice","text":"my password is","color":"blue"},{"user":"bruno","text":"hunter9secret value","color":"blue"}]
        q=self.q(msgs); self.assertNotIn("hunter",str(q))
        self.assertEqual([t for _,t in q],["[redacted]","[redacted]"])
    def test_dedupe_cap_limit_with_extras_small(self):
        msgs=[dict(user="alice",text=t,color="blue") for t in TEXTS[:4]]
        self.assertEqual(self.q(msgs),[("alice",TEXTS[0]),("alice",TEXTS[1])])
        r=avatar.audience_queue([dict(m,color="blue") for m in CLEAN[:3]],limit=2)
        self.assertEqual(len(r["queue"]),2); self.assertEqual(r["dropped"],1)
if __name__=="__main__": unittest.main()
