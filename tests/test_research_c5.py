import os,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from test_research_synthesis import SOURCES,GOOD_REPORT
F="- Demand, not nostalgia alone, is driving extra nights: added dates followed first-market sales [S1]."
class C5(unittest.TestCase):
 def test_object_lowercase_entity(self):
  for claim in ["- Fans praised zorblax arena after early sales [S1].",
                "- Promoters chose zorblax for extra nights after early sales [S1].",
                "- Demand rewarded zorblax promotions after early sales [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertFalse(ok,(claim,r))
  for claim in ["- Fans praised the arena after early sales [S1].",
                "- Promoters chose extra nights after early sales [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertTrue(ok,(claim,r))
 def test_general_door_raw_prose_held(self):
  ev={"web findings":"Raw passage about arena dates across north america for spring with presale windows opening in stages and support acts rotating by city promoters said demand exceeded previous cycle "+"more raw source prose here "*30+" https://example.com/x"}
  out=app._deliverable_from_evidence("money","task",ev,"")
  self.assertNotIn("Raw passage about arena",out)
  self.assertIn("held as evidence",out)
  self.assertIn("https://example.com/x",out)
 def test_segmented_subthreshold(self):
  claim="- Promoters really said demand in first markets clearly exceeded previous cycle so extra nights were added [S1]."
  ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
  self.assertFalse(ok,r)
 def test_accent_publisher_equivalence(self):
  srcs=[dict(SOURCES[0],text="Café Lumière announced extra nights after demand rose in first markets.",publisher="Zorblax Gazette"),SOURCES[1],SOURCES[2]]
  for claim in ["- Cafe Lumiere announced extra nights after early sales [S1].",
                "- café lumière announced extra nights after early sales [S1].",
                "- According to zorblax gazette, demand rose after early sales [S1].",
                "- According to cafe lumiere, demand rose after early sales [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),srcs)
   self.assertTrue(ok,(claim,r))
  ok,r=app._research_quality(GOOD_REPORT.replace(F,
   "- According to quuxly gazette, demand rose after early sales [S1]."),srcs)
  self.assertFalse(ok,r)
 def test_comma_a_hundred_operands(self):
  srcs=[dict(SOURCES[0],text="Sales were 1,000 units in first market and 200 units in second; also a hundred units online and sixty in stores."),SOURCES[1],SOURCES[2]]
  for claim in ["- Combined sales were a derived total of 1,200 units (1,000 plus 200) across markets [S1].",
                "- Combined sales were a derived total of one hundred sixty units (a hundred plus sixty) across markets [S1].",
                "- Combined sales were a derived total of 160 units (a hundred plus sixty) across markets [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),srcs)
   self.assertTrue(ok,(claim,r))
  ok,r=app._research_quality(GOOD_REPORT.replace(F,
   "- Combined sales were a derived total of 1,300 units (1,000 plus 200) across markets [S1]."),srcs)
  self.assertFalse(ok,r)
 def test_health_v7(self):
  self.assertIn("quality-gate-v7",open(app.__file__).read())
if __name__=="__main__": unittest.main()
class BreakerC5(unittest.TestCase):
 def test_breaker_incorporated(self):
  for claim in ["- Fans mentioned zorblax arena after early sales [S1].",
                "- The crowd praises zorblax arena after early sales [S1].",
                "- Fans praised the new zorblax arena after early sales [S1].",
                "- Fans talked about zorblax arena after early sales [S1].",
                "- Fans praised the arena and zorblax after early sales [S1].",
                "- Fans praised xy arena after early sales [S1].",
                "- Promoters really clearly said demand in first markets evidently exceeded previous cycle so extra nights were reportedly added [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertFalse(ok,(claim,r))
  for claim in ["- Fans praised acoustics after early sales [S1].",
                "- Promoters chose transparency after early sales [S1].",
                "- Fans praised warmly the arena after early sales [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertTrue(ok,(claim,r))
  srcs=[dict(SOURCES[0],text="Sales were 1,000 units in first market and 200 units in second; also a hundred units online and sixty in stores."),SOURCES[1],SOURCES[2]]
  for claim in ["- Combined sales were a derived total of 200 units (1,000 plus 200) across markets [S1].",
                "- Combined sales were a derived total of a hundred ninety units (a hundred plus ninety) across markets [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),srcs)
   self.assertFalse(ok,(claim,r))
  ok,r=app._research_quality(GOOD_REPORT.replace(F,
   "- Combined sales were a derived total of one thousand two hundred units (1,000 plus 200) across markets [S1]."),srcs)
  self.assertTrue(ok,r)
  srcs2=[dict(SOURCES[0],text="Café Lumière announced extra nights after demand rose.",publisher="Zorblax Gazette"),SOURCES[1],SOURCES[2]]
  for claim in ["- Fans praised zorblax arena after early sales [S1].",
                "- According to zorblax quuxly, demand rose after early sales [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),srcs2)
   self.assertFalse(ok,(claim,r))
  srcs3=[dict(SOURCES[0],text="Søren Hall announced extra nights after demand rose."),SOURCES[1],SOURCES[2]]
  ok,r=app._research_quality(GOOD_REPORT.replace(F,
   "- Soren Hall announced extra nights after early sales [S1]."),srcs3)
  self.assertTrue(ok,r)
  raw="Raw passage about arena dates across north america for spring "+"more raw source prose here "*30
  for ev in [{"notes":raw[:500]},{"notes":"\n".join("- "+raw[i:i+90] for i in range(0,900,90))},
             {"web findings":"## Executive summary\n"+raw},{"web findings":raw[:110]}]:
   out=app._deliverable_from_evidence("general","task",ev,"")
   self.assertNotIn("Raw passage about arena",out,ev.keys())
class BreakerRerunC5(unittest.TestCase):
 def test_rerun_incorporated(self):
  for claim in ["- Fans praised big zorblax arena after early sales [S1].",
                "- Fans praised zorblaxity arena after early sales [S1].",
                "- Fans adored zorblax arena after early sales [S1].",
                "- zorblax arena hosted extra nights after early sales [S1].",
                "- Promoters said demand in first cities markets exceeded the previous cities cycle so extra nights were cities added in two after early sales [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),SOURCES)
   self.assertFalse(ok,(claim,r))
  raw="Raw passage about arena dates across north america for spring "+"more raw source prose here "*30
  ev={f"notes{i}":raw[i*60:(i+1)*60] for i in range(15)}
  self.assertNotIn("Raw passage about arena",
   app._deliverable_from_evidence("general","task",ev,""))
  ev={"notes":"## Executive summary\n"+raw+"\n## Findings\nx\n## Sources\ny"}
  self.assertNotIn("Raw passage about arena",
   app._deliverable_from_evidence("general","task",ev,""))
  srcs=[dict(SOURCES[0],text="Sales were 1,000 units and 200 units; also a hundred units online and sixty in stores."),SOURCES[1],SOURCES[2]]
  for claim in ["- Combined sales were a derived total of 200 units (1,000 × 200) across markets [S1].",
                "- Combined sales were a derived total of 1,260 units (1,000 + 200 + 60) across markets [S1]."]:
   ok,r=app._research_quality(GOOD_REPORT.replace(F,claim),srcs)
   self.assertEqual(ok,claim.startswith("- Combined sales were a derived total of 1,260"),(claim,r))
