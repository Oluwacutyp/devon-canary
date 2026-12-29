import os,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1";os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class Fix9(unittest.TestCase):
 def test_short_labelled_evidence_shown_long_raw_held(self):
  ev={"research":"Topic: Killers touring\nWikipedia (live): Mark Stoermer on hiatus since 2016\nHacker News (live): no hits"}
  out=app._deliverable_from_evidence("general","task",ev,"summary")
  self.assertIn("Mark Stoermer",out)
  raw={"web findings":"Raw passage about arena dates "+"more raw prose here "*40+" https://example.com/x"}
  out2=app._deliverable_from_evidence("money","task",raw,"")
  self.assertNotIn("Raw passage",out2);self.assertIn("held as evidence",out2)
 def test_gate_plain_words_not_entities_fabrication_still_fails(self):
  src=[{"id":"S1","title":"Mark Stoermer - Wikipedia","url":"https://en.wikipedia.org/wiki/Mark_Stoermer","publisher":"Wikipedia","text":"Mark Stoermer stepped back from touring in 2016 and returns for select shows. "*4},
       {"id":"S2","title":"Killers tour news","url":"https://example.com/k","publisher":"example.com","text":"No new arena run was announced; festival slots remain visible. "*4},
       {"id":"S3","title":"Live briefing","url":"https://example.org/l","publisher":"example.org","text":"Veteran acts tour in shorter bursts leaning on festivals. "*4}]
  body=("# The Killers - Touring Status\n\n## Executive summary\n"
   "Mark Stoermer joins select shows only [S1]; no arena run is confirmed [S2][S3].\n\n"
   "## Findings\n- Stoermer remains selective [S1].\n- Festival slots are visible [S2].\n- Shorter bursts shape touring [S3].\n\n"
   "## Evidence\nReference and news sources align [S1][S2][S3].\n\n"
   "## Disagreements\nNone material [S2].\n\n## Gaps\nWhether Stoermer returns is unconfirmed [S1].\n\n"
   "## Implications\nWatch official channels [S2]. "+"Weighing cited evidence, selectivity matters [S1][S2][S3]. "*18+"\n\n"
   "## Follow-up questions\n- Any 2027 dates?\n\n## Sources\n- [S1] x\n- [S2] y\n- [S3] z\n")
  ok,r=app._research_quality(body,src);self.assertTrue(ok,r)
  bad=body.replace("Reference and news","Zorblax and news")
  ok2,r2=app._research_quality(bad,src);self.assertFalse(ok2,r2)
 def test_duplicate_deliverable_not_inlined_twice_guard(self):
  src=open(app.__file__).read()
  self.assertIn("_reply_head in _inline",src)
if __name__=="__main__":unittest.main()
