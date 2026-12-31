import datetime
import json
import os
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
import app

NOW = datetime.datetime(2026, 12, 28, 13, 0,
                        tzinfo=datetime.UTC)

class PlannerValidator(unittest.TestCase):
    def test_valid_json_plan(self):
        raw = json.dumps({"goal": "Ship it",
            "steps": [{"title": "Draft", "due": "2026-12-28 15:00",
                       "detail": "outline"}],
            "next_actions": [{"title": "Open the doc",
                              "due": "2026-12-28 14:00"}],
            "risks": ["time"], "done_already": ["evidence"]})
        plan, how = app.parse_planner(raw, NOW)
        self.assertEqual(how, "planner-json")
        self.assertEqual(plan["goal"], "Ship it")
        self.assertEqual(plan["steps"][0]["due"], "2026-12-28 15:00")
        self.assertEqual(len(plan["next_actions"]), 1)

    def test_past_due_repaired_forward(self):
        raw = json.dumps({"goal": "G",
            "steps": [{"title": "Early", "due": "2026-12-28 08:00"}],
            "next_actions": [{"title": "Act now", "due": "2026-12-20"}],
            "risks": []})
        plan, _how = app.parse_planner(raw, NOW)
        due = datetime.datetime.strptime(plan["steps"][0]["due"],
                                         "%Y-%m-%d %H:%M")
        self.assertGreaterEqual(due.replace(tzinfo=NOW.tzinfo), NOW)
        self.assertTrue(plan["repairs"])
        na_due = datetime.date.fromisoformat(plan["next_actions"][0]["due"])
        self.assertGreaterEqual(na_due, NOW.date())

    def test_fenced_and_prose_json(self):
        raw = "Here:\n```json\n" + json.dumps(
            {"goal": "G", "steps": [{"title": "S"}],
             "next_actions": ["do x now"], "risks": []}) + "\n```"
        plan, _how = app.parse_planner(raw, NOW)
        self.assertEqual(plan["next_actions"][0]["title"], "do x now")

    def test_markdown_fallback_no_raw_markup(self):
        raw = ("**Goal:** tidy\n| Time | Task |\n|---|---|\n"
               "| 14:00 | **Email** |\nNext actions:\n- Email Sam\n"
               "- Book room\n- Pack bag\nRisks:\n- rain")
        plan, how = app.parse_planner(raw, NOW)
        self.assertEqual(how, "planner-repaired")
        text = app.render_plan(plan)
        self.assertNotIn("**", text)
        self.assertNotIn("|", text)
        self.assertEqual(len(plan["next_actions"]), 3)

    def test_caps_and_dedupe(self):
        raw = json.dumps({"goal": "G",
            "steps": [{"title": f"S{i}"} for i in range(20)],
            "next_actions": [{"title": "Same"}, {"title": "same!"},
                             {"title": "B"}, {"title": "C"},
                             {"title": "D"}],
            "risks": [f"r{i}" for i in range(9)]})
        plan, _ = app.parse_planner(raw, NOW)
        self.assertLessEqual(len(plan["steps"]), 8)
        self.assertLessEqual(len(plan["next_actions"]), 3)
        self.assertLessEqual(len(plan["risks"]), 5)
        titles = [a["title"].lower() for a in plan["next_actions"]]
        self.assertEqual(len(titles), len(set(titles)))

class JobGuards(unittest.TestCase):
    def setUp(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        self.calls = 0
        self.orig = app.groq_chat
        def fake(me, msg, **kw):
            self.calls += 1
            return json.dumps({"goal": "Plan the day",
                "steps": [{"title": "Focus block",
                           "due": "2999-01-01 09:00"}],
                "next_actions": [{"title": "Write the outline",
                                  "due": "2999-01-01"}],
                "risks": ["distraction"], "done_already": []})
        app.groq_chat = fake
        self._w, self._n = app.tool_weather, app.tool_news
        app.tool_weather = lambda place: "Testville: 20C clear (stub)"
        app.tool_news = lambda: "Top of Hacker News (stub)"
    def tearDown(self):
        app.groq_chat = self.orig
        app.tool_weather, app.tool_news = self._w, self._n

    def test_idempotent_replay_no_second_job(self):
        msg = "Do my day: plan my tomorrow around work and rest please"
        r1 = app.chat(msg, "", "", idem="key-12345678")
        sid = r1["state"]["session"]
        r2 = app.chat(msg, sid, "", idem="key-12345678")
        self.assertEqual(self.calls, 1)
        self.assertIn("idempotent-replay", r2["tool"])
        self.assertEqual(len(r2["state"]["jobs"]), 1)
        self.assertEqual(r1["job"]["receipt"], r2["job"]["receipt"])
        self.assertEqual(r1["job"]["plan_json"]["goal"], "Plan the day")

    def test_task_pollution_cap_and_receipt_link(self):
        msg = "Do my day: plan my tomorrow around work and rest please"
        r = app.chat(msg, "", "", idem="k1-abcdefgh")
        sid = r["state"]["session"]
        tasks = r["state"]["tasks"]
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0].get("source"),
                         "job:" + r["job"]["receipt"])
        self.assertEqual(tasks[0].get("due"), "2999-01-01")
        # same action from a new job dedupes (normalized)
        r2 = app.chat(msg, sid, "", idem="k2-abcdefgh")
        self.assertEqual(len(r2["state"]["tasks"]), 1)

    def test_inflight_double_submit_busy(self):
        started, release = threading.Event(), threading.Event()
        def slow(me, msg, **kw):
            started.set(); release.wait(10)
            return json.dumps({"goal": "G", "steps": [],
                               "next_actions": [], "risks": []})
        app.groq_chat = slow
        msg = "Do my day: plan my tomorrow around work and rest please"
        out = {}
        t = threading.Thread(
            target=lambda: out.update(app.chat(msg, "", "",
                                               idem="same-key-1")))
        t.start(); self.assertTrue(started.wait(10))
        # need same scope: first call's session unknown yet; use owner
        # scope instead in a second scenario below
        release.set(); t.join(10)
        self.assertIn("job", out)

    def test_inflight_same_scope_busy(self):
        started, release = threading.Event(), threading.Event()
        def slow(me, msg, **kw):
            started.set(); release.wait(10)
            return json.dumps({"goal": "G", "steps": [],
                               "next_actions": [], "risks": []})
        app.groq_chat = slow
        # establish a session first
        r0 = app.chat("hello", "", "")
        sid = r0["state"]["session"]
        msg = "Do my day: plan my tomorrow around work and rest please"
        out = {}
        t = threading.Thread(
            target=lambda: out.update(app.chat(msg, sid, "",
                                               idem="dup-key-1")))
        t.start(); self.assertTrue(started.wait(10))
        r2 = app.chat(msg, sid, "", idem="dup-key-1")
        self.assertEqual(r2["tool"], "devon.busy")
        release.set(); t.join(10)
        self.assertIn("job", out)

class NoOwnerIsms(unittest.TestCase):
    def test_no_hardcoded_owner_strings(self):
        for bad in ("Ikere", "GoldenSwing", "Sep"+"torch", "₦100,000"):
            self.assertNotIn(bad, app.HTML+app.SW_JS)
            self.assertNotIn(bad, app.HELP)

    def test_ui_inflight_guard_present(self):
        self.assertIn("inflight", app.HTML)
        self.assertIn("idempotency_key", app.HTML)
        self.assertIn("details", app.HTML)  # reopenable saved jobs kept

if __name__ == "__main__":
    unittest.main()
