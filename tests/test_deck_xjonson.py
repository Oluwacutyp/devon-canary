import os,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Deck(unittest.TestCase):
 def me(self): return {"media":[],"gallery":[],"artifacts":[]}
 def test_outline_deck(self):
  me=self.me(); out,tool=app._media_command(me,"make a slide deck about Devon: memory; research; proof","x")
  self.assertEqual(tool,"media.deck"); self.assertIn("Slide 2 — memory",out)
  self.assertIn("Visual: generate image of",out); self.assertTrue(me["artifacts"])
 def test_topic_carousel_no_fabrication(self):
  me=self.me(); out,tool=app._media_command(me,"make a carousel about saving money","x")
  self.assertEqual(tool,"media.carousel"); self.assertIn("Card 1",out)
  self.assertIn("Devon will not invent it",out)
 def test_secret_refused(self):
  me=self.me(); out,tool=app._media_command(me,"make slides about api_key=supersecretvalue123","x")
  self.assertEqual(tool,"media.deck.refused"); self.assertNotIn("supersecret",out)
  self.assertFalse(me["artifacts"])
 def test_help_and_caps(self):
  me=self.me(); out,tool=app._media_command(me,"make a deck","x")
  self.assertEqual(tool,"media.deck.help")
  many="make slides about T: " + "; ".join(f"point{i}" for i in range(30))
  out,tool=app._media_command(me,many,"x"); self.assertNotIn("point15",out)
 def test_no_hijack(self):
  me=self.me()
  for q in ["what is a slide deck","make a deck of cards","create presentation skills training for staff","make slides for the playground: steel"]:
   self.assertIsNone(app._media_command(me,q,"x"),q)
  out,tool=app._media_command(me,"please make a deck about pricing","x")
  self.assertEqual(tool,"media.deck")
 def test_secret_variants(self):
  for q in ["make slides about api key = supersecretvalue123","make slides about password hunter2xyz99",
            "make carousel about T: intro; password hunter2xyz99; outro",
            "make slides about sk-" + "proj-abcdefghijklmnop","make slides about card 4111 1111 1111 1111"]:
   me=self.me(); out,tool=app._media_command(me,q,"x")
   self.assertTrue(tool.endswith(".refused"),(q,tool)); self.assertFalse(me["artifacts"])
 def test_short_points_and_colon(self):
  me=self.me(); out,tool=app._media_command(me,"make a deck about AI; ML; NLP","x")
  self.assertIn("Slide 2 — ML",out)
  out,tool=app._media_command(me,"make deck about Devon: memory","x")
  self.assertIn("Slide 2 — memory",out)
  out,tool=app._media_command(me,"make deck about 10:30 standup; agenda; blockers","x")
  self.assertIn("10:30 standup",out)
if __name__=="__main__": unittest.main()
