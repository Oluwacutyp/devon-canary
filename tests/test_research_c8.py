import os,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from test_research_synthesis import SOURCES,GOOD_REPORT
F="- Demand, not nostalgia alone, is driving extra nights: added dates followed first-market sales [S1]."
SRCS=[dict(SOURCES[0],publisher="Zorblax Gazette"),SOURCES[1],SOURCES[2]]
class C8(unittest.TestCase):
 def test_lowercase_object(self):
  for claim in ["- According to Zorblax Gazette, fans praised quuxly after early sales [S1][S3].",
                "- Fans praised quuxly after early sales [S1].",
                "- Promoters credited zorblax for the extra nights [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SRCS if "Zorblax" in claim else SOURCES)
   self.assertFalse(ok,(claim,r))
  for claim in ["- According to Zorblax Gazette, fans praised demand after early sales [S1][S3].",
                "- Fans praised pricing after early sales [S1][S3]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SRCS if "Zorblax" in claim else SOURCES)
   self.assertTrue(ok,(claim,r))
 def test_capsyn_inorder(self):
  for claim in ["- Evenings extra were included in two towns after Organisers said interest surpassed the prior cycle [S1].",
                "- Shows additional were joined in a pair of towns after Leaders said appetite beat the past season [S1].",
                "- Dates supplementary were tacked onto a duo of municipalities after coordinators noted enthusiasm outstripped the preceding round [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertFalse(ok,(claim,r))
  ok,r=app._research_quality(GOOD_REPORT.replace(F,
   "- Extra nights in two cities followed demand in first markets exceeding the previous cycle, promoters said [S1]."),SOURCES)
  self.assertTrue(ok,r)
 def test_recap_impersonal(self):
  recap=("Dear friends,\n\nHere is your weekly recap for you. The band played arena "
   "dates across North America in spring, and presale windows opened in stages. "
   "Demand in the first markets exceeded the previous cycle. Extra nights were "
   "added in two cities. Freight costs kept rising through the season. Pricing "
   "tightened across larger rooms in every region. You can join us and book early "
   "for the next round.\n\nSee you soon,\nThe Team")
  for name in ["newsletter draft","weekly recap","draft"]:
   out=app._deliverable_from_evidence("general","write newsletter",{name:recap},"")
   self.assertNotIn("presale windows",out,name)
  legit=("Dear friends,\n\nYour weekly recap is here and we loved seeing you. "
   "We baked extra loaves for you on Saturday and you sold us out by noon. "
   "Our team thanks you for every visit, and we will save your favourite "
   "table next weekend. Please reply and tell us what you want on the menu. "
   "Join us early and book your spot with us.\n\nSee you soon,\nThe Team")
  out=app._deliverable_from_evidence("general","write newsletter",{"weekly recap":legit},"")
  self.assertIn("extra loaves",out)
 def test_health_v11(self):
  self.assertIn("quality-gate-v11",open(app.__file__).read())
if __name__=="__main__": unittest.main()
class BreakerC8(unittest.TestCase):
 def test_breaker_incorporated(self):
  for claim in ["- Fans thank quuxly after early sales [S1].",
                "- Promoters credit zorblax for the extra nights [S1].",
                "- Fans are thanking quuxly after early sales [S1].",
                "- Fans praised, warmly, quuxly after early sales [S1].",
                "- quuxly was thanked by fans after early sales [S1].",
                "- quuxly received praise from fans after early sales [S1].",
                "- Fans praised demand; quuxly earned the credit [S1].",
                "- Fans praised the act quuxly manages after early sales [S1].",
                "- According to Zorblax Gazette, fans thank quuxly after early sales [S1][S3].",
                "- Promoters remarked first-market hunger outran the last iteration, so bonus dates were inserted in two metropolises [S1].",
                "- Two metropolises gained bonus dates after first-market hunger outran the last iteration, promoters remarked [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SRCS if "Zorblax" in claim else SOURCES)
   self.assertFalse(ok,(claim,r))
  for claim in ["- Fans praised hospitality after early sales [S1].",
                "- Fans thanked volunteers after early sales [S1].",
                "- Promoters credited teamwork for the extra nights [S1].",
                "- Fans thanked crew after early sales [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertTrue(ok,(claim,r))
  you_tag=("Dear friends,\n\nHere is your weekly recap for you. The band played arena "
   "dates across North America in spring for you, and presale windows opened in stages for you. "
   "Demand in the first markets exceeded the previous cycle for you. Extra nights were added "
   "in two cities for you. Shipping costs kept rising through the season for you. Pricing "
   "tightened across larger rooms in every region for you. You can join us and book early "
   "for the next round.\n\nSee you soon,\nThe Team")
  out=app._deliverable_from_evidence("general","write newsletter",{"newsletter draft":you_tag},"")
  self.assertNotIn("presale windows",out)
  pres=("Dear Board,\n\nWe propose the following update for you and please confirm your "
   "response this week. The band plays arena dates across North America in spring, and "
   "presale windows open in stages. Demand in the first markets exceeds the previous cycle. "
   "Extra nights sit in two cities for spring. Shipping costs keep rising through the season. "
   "Pricing tightens across larger rooms in every region. Next steps: join us and book early "
   "for the next round.\n\nKind regards,\nThe Team")
  out=app._deliverable_from_evidence("general","write proposal",{"proposal":pres},"")
  self.assertNotIn("presale windows",out)
  legit_prop=("Dear Board,\n\n## Recommendation\nWe propose approval of the spring staffing "
   "plan for the venue, and please confirm the budget this week. The arena hosted twelve "
   "community events during the winter season. Presale demand exceeded the previous cycle "
   "at the box office. Freight costs rose through the season and pricing tightened across "
   "larger rooms. Staffing gaps appeared during evening changeovers in every department. "
   "The box office handled refunds after the final performance ended.\n\n## Next steps\n"
   "Please confirm approval and join us for the planning meeting on Tuesday morning.\n\n"
   "Kind regards,\nThe Team")
  out=app._deliverable_from_evidence("general","write proposal",{"proposal":legit_prop},"")
  self.assertIn("spring staffing plan",out)
  legit_memo=("To: Operations Team\nFrom: Venue Manager\nSubject: Saturday staffing plan\n\n"
   "## Recommendation\nApprove two extra shifts for Saturday evening and confirm the roster "
   "by Friday afternoon. The hall hosted a full audience during the previous weekend "
   "performance. Ticket sales exceeded the previous cycle during the spring season. Staffing "
   "gaps appeared during evening changeovers in every department. Additional ushers reduced "
   "queues at both entrances during intermission. The budget covers overtime, meals, "
   "transport, and cleaning for the evening.\n\n## Next steps\nPlease confirm the roster, "
   "publish the schedule, and brief shift leads before doors open on Saturday.\n\n"
   "Kind regards,\nOperations")
  out=app._deliverable_from_evidence("general","write memo",{"memo":legit_memo},"")
  self.assertIn("Saturday staffing",out)
