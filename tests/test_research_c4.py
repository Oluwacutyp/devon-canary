import os,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from test_research_synthesis import SOURCES,GOOD_REPORT
F="- Demand, not nostalgia alone, is driving extra nights: added dates followed first-market sales [S1]."
class C4(unittest.TestCase):
 def test_lowercase_entity(self):
  for claim in ["- zorblax arena announced extra nights this spring [S1].",
                "- According to zorblax analytics, demand rose sharply [S1].",
                "- Demand rose, and ticketmaster rival confirmed extra nights [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertFalse(ok,(claim,r))
  # common lowercase subjects still pass
  good=GOOD_REPORT.replace(F,"- The study reported demand rose after early sales [S1].")
  ok,r=app._research_quality(good,SOURCES); self.assertTrue(ok,r)
 def test_spelled_derived(self):
  srcs=[dict(SOURCES[0],text="Sales were forty units in the first market and sixty units in the second market this cycle."),
        SOURCES[1],SOURCES[2]]
  good=GOOD_REPORT.replace(F,"- Combined sales were a derived total of one hundred units (forty plus sixty) across markets [S1].")
  ok,r=app._research_quality(good,srcs); self.assertTrue(ok,r)
  bad=GOOD_REPORT.replace(F,"- Combined sales were a derived total of ninety units (forty plus sixty) across markets [S1].")
  ok,r=app._research_quality(bad,srcs); self.assertFalse(ok,r)
 def test_rounding_precision(self):
  srcs=[dict(SOURCES[0],text="Sales were 120 units in the first market and 80.4 units in the second market."),
        SOURCES[1],SOURCES[2]]
  # true total 200.4; claiming 200.9 is outside 1-decimal rounding
  bad=GOOD_REPORT.replace(F,"- Combined sales were a derived total of 200.9 units (120 + 80.4) across markets [S1].")
  ok,r=app._research_quality(bad,srcs); self.assertFalse(ok,r)
  good=GOOD_REPORT.replace(F,"- Combined sales were a derived total of 200.4 units (120 + 80.4) across markets [S1].")
  ok,r=app._research_quality(good,srcs); self.assertTrue(ok,r)
 def test_unmarked_excerpt(self):
  lifted="- "+SOURCES[0]["text"].split(". ")[0]+" [S1]."
  ok,r=app._research_quality(GOOD_REPORT.replace(F,lifted),SOURCES)
  self.assertFalse(ok,r)
  ev={"1. research":"some evidence value with a long raw passage about arena dates across north america for spring "+"and more raw words "*20}
  out=app._deliverable_from_evidence("research","task",ev,
   "a long raw passage about arena dates across north america for spring")
  self.assertNotIn("long raw passage about arena",out)
 def test_holiday_starter_pass(self):
  for claim in ["- Memorial Day demand lifted extra nights after early sales [S1].",
                "- Ramadan demand lifted extra nights after early sales [S1].",
                "- Tickets sold quickly after early markets proved demand [S1].",
                "- Researchers reported demand rose after early sales [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertTrue(ok,(claim,r))
 def test_health_v6(self):
  self.assertIn("quality-gate-v6",open(app.__file__).read())
if __name__=="__main__": unittest.main()
class BreakerC4(unittest.TestCase):
 def test_breaker_incorporated(self):
  for claim in ["- zorblax arena will host extra nights after early sales [S1].",
                "- Demand rose sharply at zorblax arena after early sales [S1].",
                "- Extra nights were added by zorblax promotions after early sales [S1].",
                "- zorblax arena's demand drove extra nights after early sales [S1].",
                "- Demand rose sharply; zorblax confirmed extra nights [S1].",
                "- Demand rose sharply (zorblax analytics) after early sales [S1].",
                "- zorblax-backed demand drove extra nights after early sales [S1].",
                "- Demand rose ninety percent after early sales [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertFalse(ok,(claim,r))
  for claim in ["- New Year demand lifted extra nights after early sales [S1].",
                "- Per promoters, demand rose after early sales [S1].",
                "- Data from promoters showed demand rose after early sales [S1].",
                "- Mother's Day demand lifted extra nights after early sales [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertTrue(ok,(claim,r))
  srcs=[dict(SOURCES[0],text="Sales were forty units in the first market and sixty units in the second market."),
        SOURCES[1],SOURCES[2]]
  ok,r=app._research_quality(GOOD_REPORT.replace(F,
   "- Combined sales were a derived total of one hundred thousand units (forty plus sixty) across markets [S1]."),srcs)
  self.assertFalse(ok,r)
  # excerpt under Sources also fails
  bad=GOOD_REPORT+"\n- "+SOURCES[0]["text"]+" [S1].\n"
  ok,r=app._research_quality(bad,SOURCES); self.assertFalse(ok,r)
