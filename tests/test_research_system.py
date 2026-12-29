import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app
from test_research_synthesis import SOURCES, GOOD_REPORT

WORKFLOWS = ["market", "buying", "academic", "news", "due_diligence",
             "travel", "health", "tech", "nigeria_business"]

class ResearchSystem(unittest.TestCase):
    def setUp(self):
        for f in (app.HOME_FILE, app.HOME_FILE + ".bak"):
            if os.path.exists(f): os.remove(f)
        self.sess = ""

    def me(self):
        home = app.load_home()
        scopes = list(home["scopes"].values())
        return max(scopes, key=lambda m: len(m.get("artifacts") or [])
                   + len(m.get("research_library") or [])
                   + len(m.get("tasks") or []))

    def say(self, msg):
        d = app.chat(msg, session=self.sess)
        if d.get("state") and d["state"].get("session"):
            self.sess = d["state"]["session"]
        return d

    def _run(self, msg, sources=None):
        orig_collect, orig_chat = app._research_collect, app.groq_chat
        app._research_collect = lambda topic, workflow=None: (
            list(sources or SOURCES), ["web", "wikipedia", "news"])
        app.groq_chat = lambda me, m, max_tokens=800: GOOD_REPORT
        try:
            return self.say(msg)
        finally:
            app._research_collect, app.groq_chat = orig_collect, orig_chat

    def test_nine_workflows_with_intake_plan_templates(self):
        self.assertEqual(sorted(app.RESEARCH_WORKFLOWS), sorted(WORKFLOWS))
        for key, wf in app.RESEARCH_WORKFLOWS.items():
            self.assertTrue(wf["label"] and wf["template"].startswith("Research desk:"), key)
            self.assertGreaterEqual(len(wf["intake"]), 3, key)
            self.assertGreaterEqual(len(wf["plan"]), 3, key)
            self.assertGreaterEqual(len(wf["queries"]), 2, key)
            self.assertTrue(wf["criteria"], key)
        src = open(app.__file__).read()
        for key in WORKFLOWS:
            self.assertIn(key, src)
        # UI templates tappable: each template prompt is in the page
        for wf in app.RESEARCH_WORKFLOWS.values():
            self.assertIn(wf["label"].split(" ", 1)[-1], src)

    def test_classify_workflows(self):
        cases = {
            "market size and competitors for POS agents in Nigeria": "market",
            "should I buy a Tecno Camon 30 or Samsung A55 under 300k": "buying",
            "academic literature review on spaced repetition": "academic",
            "latest news on the fuel price change today": "news",
            "due diligence on Acme Ltd public record": "due_diligence",
            "travel research Lagos to Abuja flights and hotels": "travel",
            "is creatine safe, health evidence and side effects": "health",
            "evaluate FastAPI vs Django for an API, benchmarks": "tech",
            "starting a POS business in Ekiti, CAC and costs": "nigeria_business",
        }
        for topic, want in cases.items():
            self.assertEqual(app._research_classify(topic), want, topic)

    def test_intake_blocks_vague_and_asks_clarifying(self):
        d = self.say("Research desk: market research")
        self.assertIn("clarify", d["reply"].lower())
        self.assertTrue(d.get("suggestions"), d)
        me = self.me()
        self.assertTrue(me.get("research_pending"))
        self.assertFalse([a for a in me["artifacts"]
                          if a.get("kind") == "research"])

    def test_run_has_evidence_table_confidence_library(self):
        d = self._run("Research desk: should I buy a Tecno Camon 30 "
                      "or Samsung A55 under ₦300,000 in Nigeria")
        job = d["job"]
        self.assertEqual(job["workflow"], "buying")
        self.assertIn("confidence", job)
        self.assertTrue(0 <= job["confidence"]["score"] <= 100)
        me = self.me()
        art = me["artifacts"][-1]["content"]
        self.assertIn("## Evidence table", art)
        self.assertIn("| Source |", art)
        self.assertIn("## Confidence", art)
        self.assertIn("## Research plan", art)
        lib = me["research_library"]
        self.assertEqual(len(lib), 1)
        self.assertEqual(lib[0]["workflow"], "buying")
        self.assertEqual(lib[0]["artifact_id"], job["artifact_id"])
        self.assertIn("research_library", d["state"])
        self.assertIn("research_templates", d["state"])

    def test_source_quality_and_near_duplicate_dedupe(self):
        rows = [
            dict(SOURCES[0], url="https://www.gov.ng/report",
                 publisher="gov.ng", kind="web", date="2026-12-20"),
            dict(SOURCES[0], url="https://mirror.example/copy",
                 title="Copy of the same announcement text here"),
            dict(SOURCES[2], kind="discussion", publisher="forum",
                 url="https://forum.example/x", date="2019-01-01"),
        ]
        q = [app._research_source_quality(r) for r in rows]
        self.assertGreater(q[0]["score"], q[2]["score"])
        self.assertIn(q[0]["grade"], "AB")
        out = app._research_dedupe(rows)
        self.assertEqual(len(out), 2)  # near-duplicate text dropped

    def test_library_commands_tasks_calendar_watch_export_share(self):
        self._run("Research desk: market size and competitors for "
                  "POS agents in Nigeria 2026")
        d = self.say("my research library")
        self.assertIn("POS", d["reply"])
        d = self.say("add research follow-ups as tasks")
        self.assertIn("task", d["reply"].lower())
        me = self.me()
        self.assertTrue(any("research" in t["text"].lower()
                            or "cities" in t["text"].lower()
                            or "prices" in t["text"].lower()
                            for t in me["tasks"]), me["tasks"])
        d = self.say("add research review to calendar tomorrow 9am")
        self.assertIn("calendar", d["reply"].lower())
        me = self.me()
        self.assertTrue(me["events"], me)
        d = self.say("watch this research weekly")
        self.assertIn("watch", d["reply"].lower())
        me = self.me()
        self.assertTrue(any(s.get("kind") == "job" and
                            "Research desk" in s["text"]
                            for s in me["schedules"]), me["schedules"])
        self.assertTrue(me["research_library"][-1]["watch"]["active"])
        d = self.say("export my last research")
        self.assertIn("export", d["reply"].lower())
        me = self.me()
        self.assertTrue(any(a.get("kind") == "research-export"
                            for a in me["artifacts"]))
        d = self.say("share my last research")
        self.assertIn("share", d["reply"].lower())
        self.assertIn("S1", d["reply"])
        d = self.say("stop watching this research")
        me = self.me()
        self.assertFalse(me["research_library"][-1]["watch"]["active"])

    def test_rerun_and_templates_command(self):
        self._run("Research desk: latest news on fuel prices in "
                  "Nigeria today")
        d = self._run("rerun my last research")
        me = self.me()
        self.assertGreaterEqual(me["research_library"][-1]["reruns"], 1)
        d = self.say("research templates")
        for wf in app.RESEARCH_WORKFLOWS.values():
            self.assertIn(wf["label"].split(" ", 1)[-1], d["reply"])

    def test_health_safety_and_due_diligence_public_only(self):
        d = self._run("Research desk: is creatine safe health "
                      "evidence side effects dosage")
        me = self.me()
        art = me["artifacts"][-1]["content"].lower()
        self.assertIn("not medical advice", art)
        prompt = app._research_prompt("creatine safety", SOURCES,
                                      workflow="health")
        self.assertIn("no diagnosis", prompt.lower())
        prompt = app._research_prompt("Acme Ltd", SOURCES,
                                      workflow="due_diligence")
        self.assertIn("public", prompt.lower())
        self.assertIn("private", prompt.lower())

    def test_buying_topic_and_relevance_reject_dictionary_junk(self):
        topic = app._research_topic(
            "Research desk: should I buy a Tecno Camon 30 or Samsung "
            "Galaxy A55 under \u20a6300,000 in Nigeria")
        self.assertNotIn("should", topic.lower())
        self.assertIn("Tecno Camon 30", topic)
        junk = {"title": "Should - Grammar - Cambridge Dictionary",
                "url": "https://dictionary.cambridge.org/should",
                "publisher": "cambridge.org", "date": "", "kind": "web",
                "snippet": "should definition", "text": "should " * 60}
        self.assertFalse(app._research_relevant(junk, topic))
        good = dict(junk, title="Tecno Camon 30 price in Nigeria",
                    snippet="Camon 30 vs Galaxy A55 camera battery")
        self.assertTrue(app._research_relevant(good, topic))
        # uncited money claims fail the gate
        bad = GOOD_REPORT.replace("## Evidence", "Rent is \u20a680,000 and margin is 25%.\n\n## Evidence")
        ok, reasons = app._research_quality(bad, SOURCES)
        self.assertFalse(ok)
        self.assertTrue(any("uncited" in r for r in reasons), reasons)

    def test_research_action_api(self):
        d = self._run("Research desk: travel research Lagos to Abuja "
                      "flights hotels visa")
        sess = self.sess
        out = app.research_action("library", session=sess)
        self.assertTrue(out["research_library"])
        out = app.research_action("templates", session=sess)
        self.assertEqual(len(out["research_templates"]), 9)
        out = app.research_action("export", session=sess, research_id="last")
        self.assertIn("content", out["export"])
        self.assertIn("evidence", out["export"])

if __name__ == "__main__":
    unittest.main()
