import json, os, sys, tempfile, unittest
from unittest import mock
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

KILLERS = ("Research desk: Document the current status of The Killers' "
           "touring activities, cite sources, highlight disagreements "
           "or gaps")
EVIDENCE = ("Topic: The Killers touring\n"
            "Wikipedia (live): Mark Stoermer: bassist on touring "
            "hiatus since 2016, joins select shows only\n"
            "Hacker News (Algolia, live): no hits")
DELIVERABLE = ("# The Killers — touring status\n\n"
               "## Findings\n- Mark Stoermer has been on a touring "
               "hiatus since 2016 and joins select shows only "
               "[Wikipedia].\n- No recent tour announcement was found "
               "in the live sources checked [Hacker News].\n\n"
               "## Disagreements and gaps\n- Sources do not confirm "
               "whether Stoermer returns for future dates.\n\n"
               "## Sources\n- Wikipedia (live search)\n"
               "- Hacker News via Algolia (live search)")

SOURCES = [
    {"id": "S1", "title": "Mark Stoermer - Wikipedia",
     "url": "https://en.wikipedia.org/wiki/Mark_Stoermer",
     "publisher": "Wikipedia", "date": "", "kind": "encyclopedia",
     "text": "Mark Stoermer is the bassist. He stepped back from "
             "touring in 2016 and returns for select shows. " * 4,
     "snippet": ""},
    {"id": "S2", "title": "Killers tour news",
     "url": "https://example.com/killers", "publisher": "example.com",
     "date": "2026-12-01", "kind": "news",
     "text": "No new arena run was announced this month; festival "
             "slots remain the visible live activity. " * 4,
     "snippet": ""},
    {"id": "S3", "title": "Live music briefing",
     "url": "https://example.org/live", "publisher": "example.org",
     "date": "", "kind": "web",
     "text": "Veteran acts tour in shorter bursts now, leaning on "
             "festivals and residencies over long hauls. " * 4,
     "snippet": ""}]
REPORT = ("# The Killers — Touring Status\n\n"
          "## Executive summary\nMark Stoermer has been on a touring "
          "hiatus since 2016 and joins select shows only [S1]; no new "
          "arena run is confirmed [S2][S3].\n\n"
          "## Findings\n- Stoermer remains selective [S1].\n"
          "- Festival slots are the visible activity [S2].\n"
          "- Shorter bursts and residencies shape veteran touring [S3].\n"
          "- Selective appearances, not a full arena run, are the "
          "pattern the cited sources support [S1][S2].\n"
          "- The absence of a new announcement in the checked "
          "sources is a gap to name, not proof that nothing is "
          "planned [S2][S3].\n\n"
          "## Evidence\nReference and news sources align [S1][S2], "
          "in a market favouring shorter bursts [S3].\n\n"
          "## Disagreements\nNone material; absence of announcement "
          "is not proof of inactivity [S2].\n\n"
          "## Gaps\nWhether Stoermer returns full-time is "
          "unconfirmed [S1].\n\n"
          "## Implications\nWatch official channels [S2].\n\n"
          "## Follow-up questions\n- Any 2027 dates?\n\n"
          "## Sources\n- [S1] Mark Stoermer - Wikipedia — "
          "https://en.wikipedia.org/wiki/Mark_Stoermer\n"
          "- [S2] Killers tour news — https://example.com/killers\n"
          "- [S3] Live music briefing — https://example.org/live\n"
          )
REPORT = REPORT.replace(
    "## Implications\nWatch official channels [S2].\n",
    "## Implications\nWatch official channels [S2]. "
    + "Weighing the cited evidence carefully, the selective "
      "pattern matters more than any single announcement gap, "
      "because the sources agree on selectivity while differing "
      "only on what silence means [S1][S2][S3]. " * 6 + "\n")

class ArtifactBody(unittest.TestCase):
    def _me(self):
        return app._blank()
    def test_research_artifact_is_findings_not_plan(self):
        plan = {"summary": "Stoermer remains on touring hiatus; "
                           "no new dates confirmed in live sources.",
                "goal": "Document the current status of The Killers' "
                        "touring activities, cite sources, highlight "
                        "disagreements or gaps",
                "deliverable": DELIVERABLE,
                "steps": [{"title": "Extract touring information",
                           "due": "2999-01-01 20:00",
                           "detail": "Pull Wikipedia entry"}],
                "next_actions": [{"title": "Check official channels",
                                  "due": "2999-01-02"}],
                "risks": ["sources may lag"], "done_already": []}
        me = self._me()
        with mock.patch.object(app, "_research_collect",
                               return_value=(SOURCES, ["wikipedia", "news"])), \
             mock.patch.object(app, "groq_chat",
                               return_value=REPORT):
            reply, tool, job = app.messy_job(me, KILLERS, False)
        art = me["artifacts"][-1]
        self.assertIn("Mark Stoermer has been on a touring hiatus",
                      art["content"])
        self.assertIn("## Sources", art["content"])
        self.assertNotIn("Goal:", art["content"])
        self.assertNotIn("\nPlan:", art["content"])
        self.assertNotIn("Extract touring information", art["content"])
        # plan/thinking kept, but as separate folded metadata
        self.assertIn("Synthesize", art.get("plan", ""))
        # title is a document title, not the truncated instruction
        self.assertNotIn("Document the current status", art["title"])
        self.assertIn("Killers", art["title"])
        self.assertFalse(art["title"].endswith("highlight di"))
        # summary distinct from body
        self.assertIn("hiatus", art["summary"])
        self.assertNotEqual(art["summary"], art["content"][:len(art["summary"])])
    def test_fallback_artifact_built_from_evidence_values(self):
        me = self._me()
        with mock.patch.object(app, "_research_collect",
                               return_value=(SOURCES, ["wikipedia"])), \
             mock.patch.object(app, "groq_chat",
                               side_effect=RuntimeError("down")):
            app.messy_job(me, KILLERS, False)
        art = me["artifacts"][-1]
        self.assertIn("Mark Stoermer", art["content"])
        self.assertNotIn("Goal:", art["content"])
        self.assertNotIn("\nPlan:", art["content"])
        self.assertIn("Plan:", art.get("plan", ""))
        self.assertIn("partial", art["content"].lower())
    def test_general_job_artifact_is_outputs_not_thinking(self):
        me = self._me()
        plan = {"summary": "Found the touring status.",
                "steps": [{"tool": "research",
                           "args": {"topic": "Killers touring"},
                           "why": "gather"}],
                "next_actions": ["Check official channels"]}
        with mock.patch.object(app, "tool_research",
                               return_value=EVIDENCE), \
             mock.patch.object(app, "groq_chat",
                               return_value=json.dumps(plan)):
            app.general_job(me, "task: " + KILLERS, False)
        art = me["artifacts"][-1]
        self.assertIn("Mark Stoermer", art["content"])
        self.assertNotIn("General task (", art["content"])
        self.assertIn("steps:", art.get("plan", "") + art.get("thinking", ""))
        self.assertNotIn("Document the current status", art["title"])
    def test_legacy_plan_artifact_repaired_on_read(self):
        me = self._me()
        legacy = {"id": "art-legacy", "title": "Document the current "
                  "status of The Killers' touring activities, cite "
                  "sources, highlight di", "kind": "research",
                  "content": "Goal: Document the current status\n"
                             "Already done: Collected Wikipedia excerpt\n"
                             "Plan:\n1. Extract touring information "
                             "(due 2026-12-28 20:00)\n"
                             "Next 3 actions:\n- Check channels\n\n"
                             "Evidence: memory+tasks, research.sources",
                  "summary": "Stoermer on hiatus since 2016.",
                  "pinned": False, "version": 1,
                  "created": "2026-12-28 18:51 UTC",
                  "updated": "2026-12-28 18:51 UTC"}
        me["artifacts"] = [legacy]
        me["jobs"] = [{"artifact_id": "art-legacy", "door": "research",
                       "evidence_detail": [
                           {"name": "research.sources", "ok": True,
                            "detail": EVIDENCE}]}]
        rows = app._artifact_rows(me)
        art = rows[0]
        self.assertIn("Mark Stoermer", art["content"])
        self.assertNotIn("\nPlan:", art["content"])
        self.assertIn("Extract touring information", art.get("plan", ""))
        self.assertNotIn("Document the current status", art["title"])
        # idempotent
        again = app._artifact_rows(me)[0]
        self.assertEqual(again["content"], art["content"])
    def test_research_door_not_hijacked_by_facet(self):
        # "cite sources" must not trigger the citation facet refusal
        with mock.patch.object(app, "_research_collect",
                               return_value=(SOURCES, ["wikipedia"])), \
             mock.patch.object(app, "groq_chat",
                               side_effect=RuntimeError("down")):
            d = app.chat(KILLERS)
        self.assertNotIn("refused-compound", d["tool"], d["reply"])
        self.assertTrue(d["state"]["artifacts"], d["reply"])
        self.assertIn("Mark Stoermer",
                      d["state"]["artifacts"][0]["content"])
    def test_ui_renders_plan_folded_separate_from_body(self):
        self.assertIn("Plan & thinking", app.HTML)
        self.assertIn("a.plan", app.HTML)

if __name__ == "__main__":
    unittest.main()
