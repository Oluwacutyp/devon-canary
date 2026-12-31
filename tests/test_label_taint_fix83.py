import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import avatar
USERS=["alice","bruno","carla","dario","elena","farid","greta","hassan","ines","jonas","kira","liam"]
TEXTS=["hello everyone","welcome everyone","great stream tonight","thank you friends","hello friends","welcome friends","thank you everyone","great stream","hello neighbours","welcome neighbours","thank you neighbours","cheerful evening discussion"]
CLEAN=[{"user":u,"text":t} for u,t in zip(USERS,TEXTS)]
class LabelTaintFix83(unittest.TestCase):
    def q(self,msgs,limit=20):
        r=avatar.audience_queue(msgs,limit=limit)
        return [(x["user"],x["text"]) for x in r["queue"]]
    def test_split_label_value_clean_survive(self):
        msgs=CLEAN+[{"user":"mallory","text":"my password is"},{"user":"mallory2","text":"hunter9secret"}]
        q=self.q(msgs)
        self.assertEqual(q[:12],list(zip(USERS,TEXTS)))
        self.assertEqual(q[12:],[("[redacted]","[redacted]")]*2)
        self.assertNotIn("hunter",str(q))
    def test_split_clean_looking_value_redacted(self):
        msgs=[{"user":"mallory","text":"my password is"},{"user":"mallory2","text":"darkness"}]+CLEAN
        q=self.q(msgs)
        self.assertEqual(q[2:],list(zip(USERS,TEXTS)))
        self.assertNotIn("darkness",str(q))
        self.assertEqual(q[:2],[("[redacted]","[redacted]")]*2)
    def test_fragmented_label_clean_survive(self):
        msgs=CLEAN+[{"user":"a1","text":"my"},{"user":"a2","text":"password"},{"user":"a3","text":"is"},{"user":"a4","text":"darkness"}]
        q=self.q(msgs)
        self.assertEqual(q[:12],list(zip(USERS,TEXTS)))
        self.assertEqual(q[12:],[("[redacted]","[redacted]")]*4)
        self.assertNotIn("darkness",str(q))
    def test_label_user_value_same_row(self):
        msgs=CLEAN+[{"user":"password","text":"hunter9secret"}]
        q=self.q(msgs)
        self.assertEqual(q[:12],list(zip(USERS,TEXTS)))
        self.assertNotIn("hunter",str(q))
        self.assertEqual(q[12],("[redacted]","[redacted]"))
    def test_extra_keys_and_secret_oracle(self):
        msgs=[dict(m,color="blue") for m in CLEAN]+[{"user":"m","text":"my password is","color":"blue"},{"user":"m2","text":"hunter9secret","color":"blue"}]
        q=self.q(msgs)
        self.assertEqual(q[:12],list(zip(USERS,TEXTS))); self.assertNotIn("hunter",str(q))
        with self.assertRaises(ValueError):
            avatar.audience_queue(CLEAN+[{"user":"m","text":"my password is","stream_key":"s"}],limit=20)
    def test_small_split_and_dedupe_cap_limit(self):
        msgs=[{"user":"alice","text":"my password is"},{"user":"bruno","text":"darkness"},{"user":"carla","text":"hello everyone"},{"user":"dario","text":"welcome everyone"}]
        self.assertEqual(self.q(msgs),[("[redacted]","[redacted]")]*2+[("carla","hello everyone"),("dario","welcome everyone")])
        msgs=[{"user":"alice","text":t} for t in TEXTS[:4]]+[{"user":"m","text":"my password is"},{"user":"m2","text":"darkness"}]
        q=self.q(msgs)
        self.assertEqual(q[:2],[("alice",TEXTS[0]),("alice",TEXTS[1])])
        r=avatar.audience_queue(CLEAN+[{"user":"m","text":"my password is"},{"user":"m2","text":"darkness"}],limit=5)
        self.assertEqual(len(r["queue"]),5); self.assertEqual(r["dropped"],9)
if __name__=="__main__": unittest.main()
