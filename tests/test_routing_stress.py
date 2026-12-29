"""Merlin stress lane: door routing / prior context / plain / receipt /
facet gate / gateway JSON / research timeout (base 026188c2 defects).

Every case is a user-visible stress shape, stubbed at the same seams
neighbour suites use (groq_chat, weather/news/github, research collect).
"""
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
import app

JARGON = ("bursar", "honorari", "epistemolog", "hermeneutic", "ontology",
          "axiolog", "teleolog", "prosopograph", "ichthyolog",
          "herpetolog", "calcaneus", "metatarsal", "facet")


class StressBase(unittest.TestCase):
    def setUp(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        self._orig = {k: getattr(app, k) for k in
                      ("groq_chat", "tool_weather", "tool_news",
                       "tool_github", "_research_collect", "_gen_image")}
        app.tool_weather = lambda place: "Testville: 20C clear (stub)"
        app.tool_news = lambda: "Top news (stub)"
        app.tool_github = lambda kind, owner: "repos (stub)"
        app._gen_image = lambda me, prompt, style="", size="square", \
            seed=None: ("data:image/svg+xml,<svg/>", "stub", prompt,
                        "", 7)

    def tearDown(self):
        for k, v in self._orig.items():
            setattr(app, k, v)

    def brain_down(self):
        def boom(me, msg, **kw):
            raise RuntimeError("gateway timeout")
        app.groq_chat = boom


class DoorRoutingExact(StressBase):
    def test_explicit_door_prefixes_classify_exact(self):
        cases = {
            "Do my day: plan tomorrow": "day",
            "Day: plan tomorrow around rest": "day",
            "Life ops: sort my errands": "life",
            "Life: sort my errands and reminders": "life",
            "Research desk: market size in Nigeria": "research",
            "Money desk: save up for a goal": "money",
            "Money: help me save 90000 in 30 days": "money",
            "Health & study: build a study day": "health",
            "Health: build a study day with breaks": "health",
            "Create studio: 3 post angles": "create",
            "Repo rescue: plan my next ship": "repo",
            "Repo: plan my next ship from open issues": "repo",
            "Memory vault: audit what you know": "memory",
            "Memory: audit what you know about me": "memory",
            # keyword inside another door never steals the explicit door
            "Health & study: study day, logo on my gym shirt": "health",
            "Money desk: budget for a research course": "money",
            "Create studio: make a logo pack for my shop": "create",
            "tidy my notes and reminders": "life",
        }
        for msg, door in cases.items():
            self.assertEqual(app.classify_door(msg), door, msg)

    def test_explicit_door_chat_routes_not_media_or_facet(self):
        self.brain_down()
        r = app.chat("Create studio: make a logo pack for my shop, "
                     "3 angles and a caption")
        self.assertEqual((r.get("job") or {}).get("door"), "create")
        self.assertTrue((r.get("job") or {}).get("receipt"))
        r = app.chat("Money: help me save 90000 in 30 days, show the "
                     "arithmetic", r["state"]["session"])
        self.assertEqual((r.get("job") or {}).get("door"), "money")
        self.assertIn("3,000", r["reply"] + str(r["state"]["artifacts"]))


class PriorContext(StressBase):
    def test_health_money_life_after_logo_do_not_inherit_logo(self):
        self.brain_down()
        sid = app.chat("generate image of a purple logo for my shop"
                       )["state"]["session"]
        for msg, door in (
                ("Health & study: build me a study day with breaks, "
                 "movement and a wind-down", "health"),
                ("Money desk: help me save 90000 in 30 days, show "
                 "the arithmetic", "money"),
                ("Life ops: brief me, my open tasks and reminders in "
                 "one finished plan", "life")):
            r = app.chat(msg, sid)
            sid = r["state"]["session"]
            self.assertEqual((r.get("job") or {}).get("door"), door, msg)
            self.assertNotIn("logo", r["reply"].lower(), msg)
            self.assertTrue((r.get("job") or {}).get("receipt"), msg)

    def test_planner_call_carries_no_prior_chat_history(self):
        captured = {}

        def fake_post(gw, payload):
            captured["messages"] = payload["messages"]
            return {"choices": [{"message": {"content":
                    '{"summary":"Study day sequenced with breaks.",'
                    '"goal":"Study day","deliverable":"# Study day\\n'
                    'Blocks with breaks.","steps":[{"title":"Study '
                    'block one","due":"","detail":"50 minutes"}],'
                    '"next_actions":[{"title":"Study block one",'
                    '"due":""}],"risks":[],"done_already":[]}'}}],
                    "usage": {}}
        orig = {k: getattr(app, k) for k in
                ("brain_gateway", "_byok_chat", "_groq_post")}
        app.brain_gateway = lambda: "https://gateway.invalid"
        app._byok_chat = lambda me, messages, max_tokens: None
        app._groq_post = fake_post
        try:
            sid = app.chat("remember that my logo is purple and tidy"
                           )["state"]["session"]
            r = app.chat("Health & study: build me a study day with "
                         "breaks", sid)
        finally:
            for k, v in orig.items():
                setattr(app, k, v)
        blob = str(captured.get("messages") or "")
        self.assertNotIn("my logo is purple", blob)
        self.assertEqual((r.get("job") or {}).get("door"), "health")

    def test_tidy_followup_uses_prior_logo_not_facet(self):
        self.brain_down()
        sid = app.chat("generate image of a purple logo for my shop"
                       )["state"]["session"]
        r = app.chat("tidy it up in plain language", sid)
        self.assertEqual((r.get("job") or {}).get("door"), "create")
        self.assertTrue((r.get("job") or {}).get("receipt"))


class DayPlanReal(StressBase):
    def test_day_no_brain_still_real_timed_plan_and_receipt(self):
        self.brain_down()
        sid = app.chat("add task: finish the report")["state"]["session"]
        r = app.chat("Do my day: plan my tomorrow around my "
                     "commitments, deep work and rest", sid)
        job = r.get("job") or {}
        self.assertEqual(job.get("door"), "day")
        self.assertTrue(job.get("receipt"))
        self.assertTrue(job.get("artifact_id"))
        text = (r["reply"] + " " + r["thinking"]).lower()
        for marker in ("now", "next", "later", "tonight",
                       "deep work", "rest"):
            self.assertIn(marker, text)
        self.assertNotIn("review memory+tasks", text)


class PlainAndGatewayJson(StressBase):
    def test_gateway_json_never_leaks_cross_door(self):
        app.groq_chat = lambda me, msg, **kw: (
            '{"error":{"message":"gateway upstream failed",'
            '"type":"server_error","code":502}}')
        r = app.chat("Money desk: help me save 90000 in 30 days, "
                     "show the arithmetic")
        for bad in ('{"', '"error"', "gateway", "server_error", "502"):
            self.assertNotIn(bad, r["reply"])
        self.assertIn("3,000", r["reply"] + r["thinking"])
        self.assertTrue((r.get("job") or {}).get("receipt"))

    def test_clean_reply_strips_gateway_and_planner_json(self):
        raw = ('Here is the answer. {"error": {"message": "gateway '
               'down", "code": 502}} {"goal": "x", "steps": '
               '[{"title": "y"}]} Done.')
        out = app.clean_reply(raw)
        for bad in ('{"', '"error"', "gateway", '"goal"', '"steps"'):
            self.assertNotIn(bad, out)
        self.assertIn("Here is the answer.", out)

    def test_plain_language_no_facet_jargon(self):
        app.groq_chat = lambda me, msg, **kw: (
            "Your bursaries and honoraria sit under an epistemology "
            "of saving, with hermeneutics of the heel and calcaneus. "
            "Save a little each day and it adds up.")
        r = app.chat("explain saving in plain language please")
        low = r["reply"].lower()
        for bad in JARGON:
            self.assertNotIn(bad, low)
        self.assertIn("save a little", low)


class FacetGate(StressBase):
    def test_plain_chat_never_compiles_facet_machinery(self):
        t0 = time.time()
        r = app.chat("hello there, how are you today")
        self.assertLess(time.time() - t0, 8)
        self.assertIn(r["tool"], ("greet", "groq.brain", "fallback"))

    def test_real_facet_command_still_works(self):
        r = app.chat("bursary rent 5000")
        self.assertEqual(r["tool"], "doors34.bursary")


class ResearchTimeoutBrief(StressBase):
    def test_slow_collect_returns_honest_partial_brief_fast(self):
        def slow_collect(topic, workflow=None):
            time.sleep(5)
            return [], []
        app._research_collect = slow_collect
        app.RESEARCH_BUDGET_S = 2
        try:
            t0 = time.time()
            r = app.chat("Research desk: market size for POS agents "
                         "in Nigeria in 2026")
            elapsed = time.time() - t0
        finally:
            if hasattr(app, "RESEARCH_BUDGET_S"):
                del app.RESEARCH_BUDGET_S
        self.assertLess(elapsed, 4.5)
        job = r.get("job") or {}
        self.assertEqual(job.get("door"), "research")
        self.assertIn(job.get("status"), ("partial", "blocked"))
        self.assertTrue(job.get("receipt"))
        self.assertTrue(job.get("artifact_id"))
        self.assertRegex(r["reply"].lower(), r"partial|blocked|timed out")
        self.assertNotIn("findings are claimed", r["reply"].lower()
                         .replace("no findings are claimed", ""))


class EveryJobReceipt(StressBase):
    def test_research_intake_job_has_verifiable_receipt(self):
        r = app.chat("Research desk: research")
        job = r.get("job") or {}
        self.assertTrue(job.get("receipt"), job)
        sid = r["state"]["session"]
        saved = [j for j in r["state"]["jobs"]
                 if j.get("receipt") == job["receipt"]]
        self.assertTrue(saved)
        self.assertTrue(app.verify_receipt_api(
            sid, "", job["receipt"])["valid"])


if __name__ == "__main__":
    unittest.main()
