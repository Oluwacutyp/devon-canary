import os,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from test_research_synthesis import SOURCES,GOOD_REPORT
F="- Demand, not nostalgia alone, is driving extra nights: added dates followed first-market sales [S1]."
SRCS=[dict(SOURCES[0],publisher="Zorblax Gazette"),SOURCES[1],SOURCES[2]]
PROP=("# Proposal: Spring Bakery Pop-Up\n\nPrepared for: Market Committee\n"
 "Prepared by: Bakery Team\n\n## Executive summary\nWe propose a weekend "
 "pop-up serving fresh bread and coffee to families in the neighbourhood. "
 "Our team will staff the stall, bake each morning, and keep prices friendly "
 "for everyone who visits.\n\n## Timeline\nWeek one: confirm the pitch and "
 "order ingredients. Week two: bake, set up, and open to the public.\n\n"
 "## Budget\nIngredients and pitch fees come to a modest total, covered by "
 "opening weekend sales.\n\n## Next steps\nPlease reply to confirm, and we "
 "will reserve the pitch and send you the menu.")
MEMO=("To: Bakery Team\nFrom: Manager\nDate: Monday\nSubject: Spring opening\n\n"
 "Team,\n\nWe open the spring stall next weekend. Please arrive early, bring "
 "your aprons, and check the rota before Friday. Our first bake starts at "
 "dawn and we will serve coffee from eight.\n\nThanks,\nManager")
class C7(unittest.TestCase):
 def test_proposal_memo_final_shown(self):
  for name in ["proposal","final version","proposal draft"]:
   out=app._deliverable_from_evidence("general","write proposal",{name:PROP},"")
   self.assertIn("pop-up",out,name)
  for name in ["memo","final version","memorandum"]:
   out=app._deliverable_from_evidence("general","write memo",{name:MEMO},"")
   self.assertIn("spring stall",out,name)
  # raw prose under proposal/memo names still held
  raw=("Dear friends,\n\nThe band announced a run of arena dates across North "
   "America for spring, with presale windows opening in stages and support "
   "acts rotating by city. Promoters said demand in the first markets "
   "exceeded the previous cycle, so extra nights were added in two cities "
   "while freight and insurance costs kept rising and analysts said pricing "
   "would tighten further. Join us and book early.\n\nSee you soon,\nThe Team")
  for name in ["proposal","memo","final version"]:
   out=app._deliverable_from_evidence("general","task",{name:raw},"")
   self.assertNotIn("presale windows",out,name)
 def test_multicite_publisher(self):
  for claim in ["- According to Zorblax Gazette, demand rose after early sales [S1][S3].",
                "- Zorblax Gazette reported demand rose after early sales [S1][S3].",
                "- Zorblax Gazette and Wikipedia reported demand rose after early sales [S1][S2]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SRCS)
   self.assertTrue(ok,(claim,r))
  for claim in ["- Zorblax Gazette and quuxly reported demand rose after early sales [S1][S3].",
                "- Zorblax Gazette reported 500 units sold after early sales [S1][S3].",
                "- Fans praised Zorblax Gazette after early sales [S1][S3]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SRCS)
   self.assertFalse(ok,(claim,r))
 def test_synonym_reorder(self):
  for claim in ["- Evenings extra towns two in included were cycle prior surpassed interest organisers said [S1].",
                "- Shows additional cities pair in added were season earlier beat appetite promoters said [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertFalse(ok,(claim,r))
  ok,r=app._research_quality(GOOD_REPORT.replace(F,
   "- Extra nights were added in two cities after promoters said demand exceeded the previous cycle [S1]."),SOURCES)
  self.assertTrue(ok,r)
 def test_wrapper_no_reporting_verbs(self):
  raw=("Dear friends,\n\nThe band will play arena dates across North America "
   "for spring, with presale windows opening in stages and support acts "
   "rotating by city. Demand in the first markets exceeded the previous "
   "cycle, so extra nights were added in two cities while freight and "
   "insurance costs kept rising and pricing tightened further across larger "
   "rooms in every region this year. Join us and book early.\n\n"
   "See you soon,\nThe Team")
  for name in ["draft","copy","newsletter draft"]:
   out=app._deliverable_from_evidence("general","write newsletter",{name:raw},"")
   self.assertNotIn("presale windows",out,name)
 def test_health_v9(self):
  self.assertIn("quality-gate-v9",open(app.__file__).read())
if __name__=="__main__": unittest.main()
class BreakerC7(unittest.TestCase):
 def test_breaker_incorporated(self):
  raw=("# Proposal\n\nPrepared for: Committee\nPrepared by: Team\n\n"
   "## Executive summary\nWe bring you this update. The band will play arena "
   "dates across North America for spring, with presale windows opening in "
   "stages and support acts rotating by city. Demand in the first markets "
   "exceeded the previous cycle, so extra nights were added in two cities "
   "while freight and insurance costs kept rising. Pricing tightened further "
   "across larger rooms in every region. You can book early and join us.\n\n"
   "## Timeline\nSpring dates follow the presale stages.\n\n## Budget\nCosts "
   "keep rising for freight and insurance.\n\n## Next steps\nPlease reply "
   "and we will reserve your place.")
  for name in ["proposal","memo","final version","memorandum"]:
   out=app._deliverable_from_evidence("general","task",{name:raw},"")
   self.assertNotIn("presale windows",out,name)
  sprinkle=("Dear friends,\n\nWe bring you arena dates across North America "
   "for spring, with presale windows opening in stages and support acts "
   "rotating by city for you. Your demand in the first markets exceeded the "
   "previous cycle, so we added extra nights in two cities for you while "
   "freight costs kept rising and pricing tightened further across larger rooms in every region for you this year. Join us and book early.\n\nSee you soon,\nThe Team")
  out=app._deliverable_from_evidence("general","write newsletter",{"draft":sprinkle},"")
  self.assertNotIn("presale windows",out)
  for claim in ["- According to Zorblax Gazette and quuxly, demand rose after early sales [S1][S3].",
                "- According to Zorblax Gazette, quuxly, demand rose after early sales [S1][S3].",
                "- Zorblax Gazette reported 2001 units sold after early sales [S1][S2].",
                "- Zorblax Gazette reported Las Vegas demand rose after early sales [S1][S2].",
                "- Demand rose after early sales, and Zorblax Gazette's report pleased fans [S1][S3].",
                "- Cities two in added were nights extra cycle previous exceeded markets first demand said promoters amid broader context overall [S1].",
                "- City two in added were show extra season past stronger early region sales leaders said [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SRCS if "Zorblax" in claim else SOURCES)
   self.assertFalse(ok,(claim,r))
  for claim in ["- As Zorblax Gazette reported, demand rose after early sales [S1][S3].",
                "- Both Zorblax Gazette and Wikipedia reported demand rose after early sales [S1][S2].",
                "- The Zorblax Gazette reported demand rose after early sales [S1][S3].",
                "- Reporting from Zorblax Gazette shows demand rose after early sales [S1][S3].",
                "- Extra nights in two cities followed demand in first markets exceeding the previous cycle, promoters said [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SRCS if "Zorblax" in claim else SOURCES)
   self.assertTrue(ok,(claim,r))
