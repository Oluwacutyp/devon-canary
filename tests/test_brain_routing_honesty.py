"""Brain fallback / honest status / routing / extract slice.

Live stress shapes (2026-12-29): Partial card said Finished, raw
Groq 429 payload leaked into the brief, money-before-health and
tidy-before-logo routing, ambiguous pronoun ask invented a plan,
extract missed person/place/invoice and ignored JSON.
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
import app  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_research_synthesis import GOOD_REPORT, SOURCES  # noqa: E402


class ScoredRouting(unittest.TestCase):
    def test_health_beats_generic_saving(self):
        self.assertEqual(
            app.classify_door(
                "build a health plan with workouts and sleep that "
                "also helps saving money"), "health")

    def test_budget_beats_healthier(self):
        self.assertEqual(
            app.classify_door("budget for healthier food this month"),
            "money")

    def test_tidy_plus_logo_is_create(self):
        self.assertEqual(
            app.classify_door(
                "tidy up and give me 3 bakery logo names"), "create")

    def test_neighbours_unchanged(self):
        self.assertEqual(app.classify_door("tidy my notes and "
                                           "reminders"), "life")
        self.assertEqual(app.classify_door("help me save 90000 in "
                                           "30 days"), "money")
        self.assertEqual(app.classify_door("study plan for my exam"),
                         "health")
        self.assertEqual(app.classify_door("plan my tomorrow"), "day")


class AmbiguousClarify(unittest.TestCase):
    def test_pronoun_ask_clarifies_not_invents(self):
        r = app.chat("Fix it for tomorrow, make it cheaper and "
                     "healthier, and tell them yes",
                     session="ambig-fresh-1")
        self.assertEqual(r["tool"], "clarify.ambiguous")
        self.assertIn("What is 'it'", r["reply"])
        self.assertIn("haven't changed or told anyone", r["reply"])

    def test_concrete_ask_not_clarified(self):
        self.assertIsNone(app._ambiguous_clarify(
            "fix the rent plan for tomorrow, make it cheaper", {}))
        self.assertIsNone(app._ambiguous_clarify(
            "Fix it for tomorrow, make it cheaper and healthier, "
            "and tell them yes",
            {"chat": [{"you": "the meal plan", "devon": "ok"}]}))


class ExtractFieldsJson(unittest.TestCase):
    TEXT = ("Invoice INV-2026-1843: Adaeze Okafor paid £42.50 in "
            "Lagos on 1843-01-05.")

    def test_person_place_invoice_money_date_grounded(self):
        xs = app.extract_grounded(self.TEXT)
        fields = app._extract_fields(xs)
        self.assertIn("Adaeze Okafor", fields.get("person", []))
        self.assertIn("Lagos", fields.get("place", []))
        self.assertIn("INV-2026-1843", fields.get("invoice_id", []))
        self.assertIn("£42.50", fields.get("money", []))
        self.assertIn("1843-01-05", fields.get("date", []))
        for x in xs:
            self.assertEqual(self.TEXT[x["start"]:x["end"]], x["text"])
        money = [x for x in xs if x["class"] == "money"][0]
        self.assertEqual(money["attributes"]["currency"], "GBP")

    def test_chat_extract_json_parseable(self):
        r = app.chat("extract person, place, invoice_id, money, "
                     "date as JSON: " + self.TEXT,
                     session="extract-json-1")
        data = json.loads(r["reply"])
        self.assertIn("Adaeze Okafor", data["fields"]["person"])
        self.assertIn("Lagos", data["fields"]["place"])
        self.assertTrue(data["extractions"])


class HonestStatus(unittest.TestCase):
    def test_rate_limit_reason_plain_no_payload(self):
        raw = ("brain ladder exhausted: Error code: 429 - "
                "{'error': {'message': 'Rate limit reached for model "
                "openai/gpt-oss-120b on tokens per day (TPD): Limit "
                "200000, Used 198846'}}")
        out = app._brain_failure_reason(RuntimeError(raw))
        self.assertIn("rate-limited", out)
        self.assertNotIn("429", out)
        self.assertNotIn("198846", out)
        self.assertNotIn("{", out)

    def test_clip_never_mid_word(self):
        out = app._clip_words("unsupported entity " * 40, 60)
        self.assertTrue(out.endswith("…"))
        self.assertNotIn("unsupp…", out)
        self.assertLessEqual(len(out), 61)

    def test_result_card_partial_not_finished(self):
        src = open(app.__file__).read()
        card = src[src.index("function resultCard"):]
        card = card[:card.index("function wireResultCard")]
        self.assertIn('st==="partial"', card)
        self.assertIn("Partial — evidence saved, not finished", card)
        self.assertIn('st==="blocked"', card)
        self.assertIn('st==="intake"', card)


class SynthesisFallback(unittest.TestCase):
    def test_compact_retry_after_rate_limit(self):
        calls = []

        def fake(me, msg, max_tokens=800):
            calls.append((msg, max_tokens))
            if len(calls) == 1:
                raise RuntimeError(
                    "brain ladder exhausted: 429 tokens per day")
            return GOOD_REPORT

        orig_collect, orig_chat = app._research_collect, app.groq_chat
        app._research_collect = lambda topic, workflow=None, \
            deadline=None: (list(SOURCES), ["web"])
        app.groq_chat = fake
        try:
            r = app.chat("Research desk: document the Killers "
                         "touring activity, cite sources",
                         session="synth-fallback-1")
        finally:
            app._research_collect, app.groq_chat = \
                orig_collect, orig_chat
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1][1], 1200)  # compact budget
        self.assertIn("SOURCES:", calls[1][0])
        self.assertEqual((r.get("job") or {}).get("status"),
                         "complete", r["reply"][:300])


if __name__ == "__main__":
    unittest.main()
