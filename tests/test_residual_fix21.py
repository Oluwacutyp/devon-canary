import os,sys,tempfile,unittest
os.environ.setdefault("DEVON_MOCK","1"); os.environ.setdefault("DEVON_HOME",tempfile.mktemp(suffix=".json"))
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Fix21(unittest.TestCase):
 def test_newcastle_ambiguous_valid_tz_refused(self):
  self.assertEqual(app._valid_tz("newcastle"),"")
  self.assertIn("ambiguous",app.chat("time in newcastle",tz="Africa/Lagos")["reply"])
  self.assertEqual(app._valid_tz("newcastle england"),"Europe/London")
  self.assertEqual(app._valid_tz("newcastle australia"),"Australia/Sydney")
 def test_multi_refusal_segment_kept_same_device_zone(self):
  r=app.chat("time in lagos unknownville",tz="Africa/Lagos")["reply"]
  self.assertIn("unknownville",r); self.assertIn("don't recognise",r)
  r=app.chat("time in lagos and unknownville",tz="Africa/Lagos")["reply"]
  self.assertIn("unknownville",r)
  r=app.chat("time in lagos abuja",tz="Africa/Lagos")["reply"]
  self.assertIn("abuja",r); self.assertEqual(r.count("Africa/Lagos"),1)
 def test_wat_abbrev_not_airport(self):
  self.assertEqual(app._valid_tz("WAT"),"Africa/Lagos")
  self.assertIn("Africa/Lagos",app.chat("time in WAT",tz="America/Phoenix")["reply"])
  self.assertIn("Europe/Dublin",app.chat("time at wat airport",tz="Africa/Lagos")["reply"])
 def test_nelson_hobart_ambiguous_greeting24(self):
  self.assertIn("ambiguous",app.chat("time in nelson",tz="Africa/Lagos")["reply"])
  self.assertIn("ambiguous",app.chat("time in hobart",tz="Africa/Lagos")["reply"])
  self.assertEqual(app._valid_tz("nelson canada"),"America/Vancouver")
  self.assertEqual(app._valid_tz("nelson nz"),"Pacific/Auckland")
 def test_multi_ambiguous_segment_not_garbled(self):
  r=app.chat("lagos | london time",tz="Africa/Lagos")["reply"]
  self.assertIn("ambiguous",r); self.assertNotIn("lagos/which one",r)
  self.assertIsNone(app._TIME_RE.fullmatch("time in london festival"))
 def test_gmt_offset_label_case(self):
  self.assertIn("GMT-3:30",app.chat("time in gmt-3:30",tz="Africa/Lagos")["reply"])
 def test_desplit_pattern_cache_reused(self):
  out1=app._desplit_redact("mnemonic is banana orange purple silver")
  self.assertNotIn("banana",out1)
  n=len(app._DESPLIT_RE._cache); self.assertGreater(n,100)
  out2=app._desplit_redact("seed words are banana orange purple silver")
  self.assertNotIn("banana",out2)
  self.assertLessEqual(len(app._DESPLIT_RE._cache)-n,8)
if __name__=="__main__": unittest.main()
