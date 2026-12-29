import time,unittest
import app,motion
class Fix13(unittest.TestCase):
 def test_motion_clean_fast_and_correct(self):
  motion._clean("warm up hello")
  t0=time.time()
  for s in ["hello world","password is hunter2secret","the secret sauce recipe","door code is 4821"]:
   motion._clean(s)
  self.assertLess(time.time()-t0,1.0)
  self.assertNotIn("hunter2",motion._clean("password is hunter2secret"))
  self.assertEqual(motion._clean("hello world"),"hello world")
 def test_desplit_long_token_linear(self):
  t0=time.time(); r=app._desplit_redact("a"*50000); self.assertLess(time.time()-t0,10)
  self.assertEqual(r,"a"*50000)
  self.assertNotIn("A"*100,app._desplit_redact("sk-"+"A"*600))
  self.assertIn("hello",app._desplit_redact("hello "+"B"*600+" world"))
if __name__=="__main__": unittest.main()
