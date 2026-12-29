import glob,os,re,unittest
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class SwPinCurrent(unittest.TestCase):
 def test_test_pins_match_app_sw_version(self):
  # Every constitution slice pins the SW cache name. A bump that
  # skips the pins used to fail dozens of test_strings at once
  # (v80 pins vs v99 app); fail here once, naming the stale files.
  src=open(os.path.join(ROOT,"app.py")).read()
  m=re.search(r"const C='devon-v(\d+)';",src)
  self.assertIsNotNone(m,"SW cache name missing from app.py")
  current=m.group(1)
  stale=[]
  for path in sorted(glob.glob(os.path.join(ROOT,"tests","*.py"))):
   if os.path.abspath(path)==os.path.abspath(__file__):continue
   pins=set(re.findall(r"devon-v(\d+)",open(path).read()))
   if pins-{current}:
    stale.append(os.path.basename(path)+":"+",".join(sorted(pins)))
  self.assertEqual(stale,[],
   "SW pins stale vs app devon-v"+current+": "+"; ".join(stale))
if __name__=="__main__":unittest.main()
