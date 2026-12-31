import datetime
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
import app

NOW = datetime.datetime(2026, 12, 28, 13, 0, tzinfo=datetime.UTC)
# The owner's screenshot shape: planner JSON truncated mid-object, so the
# old markdown repair rendered the JSON fragments themselves as plan text.
SCREENSHOT_RAW = (
    '{"summary":"Tomorrow is sequenced around deep work and rest.",'
    '"goal":"Organize tomorrow (2026-12-29) with balanced deep work, '
    'commitments, and rest while keeping today\'s remaining time '
    'productive","steps":[{"title":"Wrap up current tasks",'
    '"due":"2026-12-28 15:30","detail":"Finish the open items"},'
    '{"title":"Deep work block","due":"2026-12-29 09:00",'
    '"detail":"One hard thing first"}],'
    '"next_actions":[{"title":"Wrap up current tasks",'
    '"due":"2026-12-28 15:30"},{"title":"Plan tomorrow blocks",'
    '"due":"2026-12-28 18:00"}],'
    '"risks":["overpacking"],"done_already":[]'
)  # note: no closing brace -- truncated at the token cap


class NoJsonLeak(unittest.TestCase):
    def test_truncated_planner_json_never_renders_raw(self):
        plan, _how = app.parse_planner(SCREENSHOT_RAW, NOW)
        text = app.render_plan(plan)
        for bad in ('{"', '"steps"', '"title"', '"goal"', "Validator"):
            self.assertNotIn(bad, text)
        self.assertIn("Wrap up current tasks", text)
        self.assertTrue(plan["next_actions"])

    def test_clean_reply_strips_think_tool_receipt_and_json(self):
        raw = ("<think>secret reasoning</think>Here is your plan.\n"
               "```json\n{\"goal\":\"x\",\"steps\":[]}\n```\n"
               "Receipt #abc123 · door: day\n"
               "tool: devon.door.day+groq.brain+planner-repaired\n"
               "Validator repairs: next_actions derived")
        out = app.clean_reply(raw)
        for bad in ("think", "secret reasoning", '{"', "Receipt",
                    "tool:", "Validator"):
            self.assertNotIn(bad, out)
        self.assertIn("Here is your plan.", out)


class FoldedThinkingCleanSummary(unittest.TestCase):
    def setUp(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        self.orig = app.groq_chat
        app.groq_chat = lambda me, msg, **kw: SCREENSHOT_RAW
        self._w, self._n = app.tool_weather, app.tool_news
        app.tool_weather = lambda place: "Testville: 20C clear (stub)"
        app.tool_news = lambda: "Top of Hacker News (stub)"

    def tearDown(self):
        app.groq_chat = self.orig
        app.tool_weather, app.tool_news = self._w, self._n

    def test_job_reply_is_summary_thinking_folded(self):
        r = app.chat("Do my day: plan my tomorrow around work and rest",
                     "", "", idem="clean-1")
        reply = r["reply"]
        for bad in ('{"', '"steps"', "Receipt", "tool:", "Validator",
                    "planner-repaired", "groq.brain"):
            self.assertNotIn(bad, reply)
        self.assertIn("Tomorrow is sequenced", reply)  # brain summary
        self.assertLess(len(reply), 600)
        # steps live in folded thinking, not the bubble
        self.assertIn("Wrap up current tasks", r["thinking"])
        self.assertIn("Deep work block", r["thinking"])
        self.assertNotIn("Deep work block", reply)
        # next actions are tappable suggestions
        self.assertIn("Wrap up current tasks", r["suggestions"])
        # history replay carries thinking, still clean
        turn = r["state"]["chat"][-1]
        self.assertIn("Deep work block", turn["thinking"])
        self.assertNotIn('{"', turn["devon"])
        # state jobs do not slip internals to the browser
        job = r["state"]["jobs"][-1]
        self.assertNotIn("evidence_detail", job)
        self.assertNotIn("brain", job)
        self.assertNotIn("repairs", job.get("plan_json") or {})

    def test_ui_folds_thinking_and_never_prints_tool(self):
        self.assertIn('class="think"', app.HTML)
        self.assertIn("<summary>💭 Thinking", app.HTML)
        self.assertNotIn("tool: ", app.HTML+app.SW_JS)
        self.assertNotIn("receipt #", app.HTML+app.SW_JS)


if __name__ == "__main__":
    unittest.main()
