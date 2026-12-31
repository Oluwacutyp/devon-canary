import os,unittest
os.environ["DEVON_MOCK"]="1"
HERE=os.path.dirname(os.path.abspath(__file__))
class Census2Fix102(unittest.TestCase):
 def test_constitution_extraction_uses_generated_sw(self):
  # fix102: capability-real13 factored SW_JS into _cap13e joins;
  # real21 appended generated SW to SRC for string pins, but
  # parse/execution still sliced raw SRC at const C=, yielding
  # invalid JS (['""",). Extraction must use generated SWGEN.
  bad=[]
  for i in range(77,100):
   s=open(os.path.join(HERE,f"test_web_constitution{i}.py")).read()
   if "sw=SWGEN" not in s or "sw=SRC[SRC.index" in s: bad.append(i)
  self.assertEqual(bad,[])
 def test_generated_sw_is_valid_shape(self):
  s=open(os.path.join(HERE,"test_web_constitution99.py")).read()
  self.assertIn("SWGEN=_ns.get('SW_JS','')",s)
 def test_shape_guard_legit_policy_phrase(self):
  import sys;sys.path.insert(0,os.path.dirname(HERE))
  import shape_guard as sg
  for t in ["Password: must be 12+ characters","Token: usage this month"]:
   self.assertEqual(sg.classify(t)[0],"pass",t)
  for t in ["password: hunter2","token: abcdefghij"]:
   self.assertEqual(sg.classify(t)[0],"redact",t)
 def test_personal_pins_current_greeting(self):
  s=open(os.path.join(HERE,"test_personal.py")).read()
  self.assertIn("Hey,?|Good",s)
if __name__=="__main__":unittest.main()
