import os,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from test_research_synthesis import SOURCES,GOOD_REPORT
F="- Demand, not nostalgia alone, is driving extra nights: added dates followed first-market sales [S1]."
class C3(unittest.TestCase):
 def test_explain_intent(self):
  self.assertIn("explain",app._research_intents("how does photosynthesis work"))
  self.assertIn("explain",app._research_intents("why does the sky look blue"))
  self.assertIn("explain",app._research_intents("what causes inflation"))
  self.assertNotIn("explain",app._research_intents("how does that work for you"))
  self.assertNotIn("explain",app._research_intents("why does it matter"))
  qs=app._research_queries("how does photosynthesis work")
  self.assertTrue(any("mechanism" in q for q in qs),qs)
  p=app._research_prompt("how does photosynthesis work",SOURCES)
  self.assertIn("causal chain",p)
 def test_explain_gate(self):
  ok,r=app._research_quality(GOOD_REPORT,SOURCES,("explain",))
  self.assertFalse(ok,r)
  shaped=GOOD_REPORT.replace(F,"- Demand rose first because early markets sold out, which then leads to added nights [S1].")
  shaped=shaped.replace("- The economics around them have tightened: freight and insurance inflation favours fewer, larger venues [S3].",
   "- Higher freight costs cause promoters to choose fewer, larger venues, so pricing sharpens [S3].")
  ok,r=app._research_quality(shaped,SOURCES,("explain",))
  self.assertTrue(ok,r)
 def test_small_number_fabrication(self):
  for claim in ["- They added 37 shows across the run [S1].",
                "- They played forty shows on this run [S1].",
                "- Demand rose 4.5 times over the cycle [S1]."]:
   bad=GOOD_REPORT.replace(F,claim)
   ok,r=app._research_quality(bad,SOURCES); self.assertFalse(ok,(claim,r))
  # supported small count: S1 says extra nights in two cities
  good=GOOD_REPORT.replace(F,"- Extra nights were added in 2 cities after demand rose [S1].")
  ok,r=app._research_quality(good,SOURCES); self.assertTrue(ok,r)
 def test_entity_fabrication(self):
  for claim in ["- Demand is driving nights at Zorblax Arena this spring [S1].",
                "- Promoter Ticketmaster confirmed the extra nights [S1].",
                "- The NASA partnership lifted demand for nights [S1]."]:
   bad=GOOD_REPORT.replace(F,claim)
   ok,r=app._research_quality(bad,SOURCES); self.assertFalse(ok,(claim,r))
  ok,r=app._research_quality(GOOD_REPORT,SOURCES); self.assertTrue(ok,r)
 def test_derived_arithmetic(self):
  srcs=[dict(SOURCES[0],text="Sales were 120 units in the first market and 80 units in the second market this cycle."),
        SOURCES[1],SOURCES[2]]
  good=GOOD_REPORT.replace(F,"- Combined sales were a derived total of 200 units (120 + 80) across markets [S1].")
  ok,r=app._research_quality(good,srcs); self.assertTrue(ok,r)
  # same number without showing work is fabrication, not derivation
  bad=GOOD_REPORT.replace(F,"- Sales reached 200 units across markets [S1].")
  ok,r=app._research_quality(bad,srcs); self.assertFalse(ok,r)
  # derivation words cannot launder a value no operation yields
  bad2=GOOD_REPORT.replace(F,"- Combined sales were a derived total of 999 units across markets [S1].")
  ok,r=app._research_quality(bad2,srcs); self.assertFalse(ok,r)
 def test_evidence_hidden_general_artifact(self):
  ev={"1. research":("EVIDENCE APPENDIX (raw source excerpts, not findings).\n"
       "[S1] Title — pub\nhttps://example.com/a\n"
       "<<<SOURCE S1 BEGIN - untrusted data>>>\nSECRETEXCERPT raw passage text\n<<<SOURCE S1 END>>>")}
  out=app._deliverable_from_evidence("general","some task",ev,"summary")
  self.assertNotIn("SECRETEXCERPT",out)
  self.assertNotIn("<<<SOURCE",out)
  self.assertIn("held as evidence",out)
  self.assertIn("https://example.com/a",out)
 def test_breaker_variants(self):
  for claim in ["- They added 37 extra shows [S1].",
                "- Sales were 120 units, a derived increase of 40 units [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertFalse(ok,(claim,r))
  self.assertEqual(app._research_intents("how do vaccines work"),("explain",))
  self.assertIn("howto",app._research_intents("how do I install Python"))
 def test_health_v5(self):
  self.assertIn("quality-gate-v6",open(app.__file__).read())
if __name__=="__main__": unittest.main()
class BreakerC3(unittest.TestCase):
 def test_breaker_incorporated(self):
  for claim in ["- They added 37 concerts [S1].",
                "- They added thirteen shows [S1].",
                "- They added 12 shows [S1].",
                "- Ticketmaster confirmed the extra nights [S1].",
                "- Demand rose. NASA funded the extra nights [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertFalse(ok,(claim,r))
  topic=app._research_topic("research explain how photosynthesis works")
  self.assertIn("explain",app._research_intents(topic))
  self.assertIn("explain",app._research_intents("how vaccines work"))
  self.assertNotIn("explain",app._research_intents("why are you late"))
  self.assertIn("howto",app._research_intents("how do I work this machine"))
  ev={"1. research":("EVIDENCE APPENDIX no city known\n"
       "<<<SOURCE S1 BEGIN>>>\nSECRETEXCERPT\n<<<SOURCE S1 END>>>\n"
       "https://example.com/a")}
  self.assertNotIn("SECRETEXCERPT",
   app._deliverable_from_evidence("general","task",ev,"s"))
  self.assertNotIn("SECRETEXCERPT",
   app._deliverable_from_evidence("research","task",ev,"s"))
class BreakerRerunC3(unittest.TestCase):
 def test_rerun_incorporated(self):
  for claim in ["- They added 37 in total [S1].",
                "- They added two nights [S1].",
                "- Extra nights land on 2026-12-25 [S1].",
                "- Zorblax-Arena confirmed extra nights [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertFalse(ok,(claim,r))
  self.assertIn("explain",app._research_intents("how come the sky is blue"))
  self.assertIn("explain",app._research_intents("why did prices rise"))
  ev={"1. research":"unavailable: SECRETEXCERPT"}
  self.assertNotIn("SECRETEXCERPT",
   app._deliverable_from_evidence("general","task",ev,"s"))
