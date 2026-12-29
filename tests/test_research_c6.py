import os,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from test_research_synthesis import SOURCES,GOOD_REPORT
F="- Demand, not nostalgia alone, is driving extra nights: added dates followed first-market sales [S1]."
SRCS=[dict(SOURCES[0],text="Cafe Lumiere announced extra nights after demand rose in first markets. Sales were ninety-nine thousand units and twenty-one hundred online plus 100 in stores.",publisher="Zorblax Gazette"),SOURCES[1],SOURCES[2]]
class C6(unittest.TestCase):
 def test_legit_long_draft_shown(self):
  draft="# Spring Sale\n\nDear friends,\n\n"+"Join us this weekend for fresh bread, warm coffee, and a friendly table in the sun. Bring your family, taste the new menu, and book early so we can save your seat. "*6+"\n\nSee you soon,\nThe Bakery Team"
  for name in ["draft","newsletter draft","email draft"]:
   out=app._deliverable_from_evidence("general","write newsletter",{name:draft},"")
   self.assertIn("Dear friends",out,name)
  raw="Raw passage about arena dates across north america for spring "+"more raw source prose here "*30
  for ev in [{"draft":raw},{"newsletter draft":"\n".join("- "+raw[i:i+90] for i in range(0,900,90))},
             {"notes":draft},{"research draft":draft}]:
   out=app._deliverable_from_evidence("general","task",ev,"")
   self.assertNotIn("Dear friends",out,ev.keys())
   self.assertNotIn("Raw passage about arena",out,ev.keys())
 def test_publisher_capitalized_subject_attribution(self):
  for claim in ["- According to Zorblax Gazette, demand rose after early sales [S1].",
                "- Zorblax Gazette reported demand rose after early sales [S1].",
                "- zorblax gazette reported demand rose after early sales [S1].",
                "- Zorblax Gazette's report noted demand rose after early sales [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SRCS)
   self.assertTrue(ok,(claim,r))
  for claim in ["- Fans praised Zorblax Gazette after early sales [S1].",
                "- Zorblax Gazette Quuxly reported demand rose after early sales [S1].",
                "- According to Zorblax Gazette Quuxly, demand rose after early sales [S1].",
                "- Zorblax Gazette reported 500 units sold after early sales [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SRCS)
   self.assertFalse(ok,(claim,r))
 def test_reorder_excerpt(self):
  for claim in ["- Added nights extra so cycle previous exceeded markets first in demand said promoters [S1].",
                "- Cycle previous the exceeded markets first in demand promoters said nights extra added [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertFalse(ok,(claim,r))
  ok,r=app._research_quality(GOOD_REPORT,SOURCES)
  self.assertTrue(ok,r)
 def test_spelled_scale_tail(self):
  for claim in ["- Combined sales were a derived total of ninety-nine thousand one hundred units (ninety-nine thousand plus 100) across markets [S1].",
                "- Combined sales were a derived total of 2,200 units (twenty-one hundred plus 100) across markets [S1].",
                "- Combined sales were a derived total of twenty-one hundred units across markets [S1].",
                "- Combined sales were a derived total of ninety-nine thousand units across markets [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SRCS)
   self.assertTrue(ok,(claim,r))
  for claim in ["- Combined sales were a derived total of ninety-eight thousand units across markets [S1].",
                "- Combined sales were a derived total of ninety-nine thousand two hundred units (ninety-nine thousand plus 100) across markets [S1].",
                "- Combined sales were a derived total of 2,300 units (twenty-one hundred plus 100) across markets [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SRCS)
   self.assertFalse(ok,(claim,r))
 def test_health_v8(self):
  self.assertIn("quality-gate-v8",open(app.__file__).read())
if __name__=="__main__": unittest.main()
class BreakerC6(unittest.TestCase):
 def test_breaker_incorporated(self):
  for claim in ["- Sales were nine thousand units across markets [S1].",
                "- Sales were one hundred online units across markets [S1].",
                "- Sales were 9 thousand units across markets [S1].",
                "- Sales were 99 hundred units across markets [S1].",
                "- According to zorblax gazette quuxly, demand rose after early sales [S1].",
                "- Fans burned Zorblax Gazette's report after early sales [S1].",
                "- Zorblax Gazette reported owning quuxly arena after early sales [S1].",
                "- According to Zorblax Gazette, quuxly arena was packed after early sales [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SRCS)
   self.assertFalse(ok,(claim,r))
  for claim in ["- Via Zorblax Gazette, demand rose after early sales [S1].",
                "- Reporting by Zorblax Gazette showed demand rose after early sales [S1].",
                "- Zorblax Gazette journalists reported demand rose after early sales [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SRCS)
   self.assertTrue(ok,(claim,r))
  ok,r=app._research_quality(GOOD_REPORT.replace(F,
   "- Extra nights were added in two cities after promoters said demand exceeded the previous cycle [S1]."),SOURCES)
  self.assertTrue(ok,r)
  for claim in ["- Cities added nights extra cycle previous exceeded markets first demand promoters said [S1].",
                "- Overall clearly matters, added nights extra so cycle previous exceeded markets first in demand said promoters [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertFalse(ok,(claim,r))
  raw=("Dear friends,\n\nThe band announced a run of arena dates across North America for spring, "
       "with presale windows opening in stages and support acts rotating by city. Promoters said "
       "demand in the first markets exceeded the previous cycle, so extra nights were added in two "
       "cities while freight and insurance costs kept rising and analysts said pricing would tighten "
       "further across larger rooms in every region this year. Join us and book early.\n\nSee you soon,\nThe Team")
  for ev,door in [({"draft":raw},"general"),({"copy":raw},"general"),({"draft":raw},"research")]:
   out=app._deliverable_from_evidence(door,"write newsletter",ev,"")
   self.assertNotIn("presale windows opening",out,(door,ev.keys()))
