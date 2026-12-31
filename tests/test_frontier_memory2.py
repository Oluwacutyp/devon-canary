"""frontier-memory2: confidence consumer + thread-scoped temporary.

Generic mechanism, unseen facts: confidence bands drive ranking /
prompt policy / brief summary; temporary facts are active only in
their originating thread, inactive in other threads and long-term
surfaces; legacy temporary facts with no thread stay inactive."""
import os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime(2026, 12, 31, 9, 0)
ME = {"identity": {"name": "Zed"}, "tasks": [], "reminders": [],
      "facts": [
          {"text": "legacy bare fact about zebras"},
          {"text": "inferred likes storms", "source": "inferred"},
          {"text": "quokka vet is on Tuesdays", "source": "taught",
           "why": "you asked me to remember it"},
          {"text": "observed market opens early", "source": "market"},
          {"text": "temporary hotel code hint", "source": "taught",
           "temporary": True, "thread_id": "chat-A"},
          {"text": "temporary legacy hint", "source": "taught",
           "temporary": True},
          {"text": "old visa code window", "source": "taught",
           "expires": "2026-01-01"}]}

class FrontierMemory2(unittest.TestCase):
    def test_bands_and_policies(self):
        self.assertEqual(app._confidence_band(0.95), "high")
        self.assertEqual(app._confidence_band(0.75), "medium")
        self.assertEqual(app._confidence_band(0.5), "low")
        self.assertEqual(app._confidence_policy(0.6),
                         "verify_before_relying")
        self.assertEqual(app._confidence_policy(0.75), "use_with_hedge")
        self.assertEqual(app._confidence_policy(0.95), "use")

    def test_thread_scoped_temporary(self):
        a = app.memory_provenance(ME, now=NOW, thread_id="chat-A")
        b = app.memory_provenance(ME, now=NOW, thread_id="chat-B")
        none = app.memory_provenance(ME, now=NOW)
        self.assertIn("temporary hotel code hint",
                      [r["text"] for r in a["active"]])
        self.assertEqual(a["thread_scoped"],
                         ["temporary hotel code hint"])
        for p in (b, none):
            self.assertNotIn("temporary hotel code hint",
                             [r["text"] for r in p["active"]])
            row = next(r for r in p["inactive"]
                       if r["text"] == "temporary hotel code hint")
            self.assertEqual(row["excluded_reason"], "temporary")
            self.assertEqual(row["scope"], "thread")
        # legacy temporary with no thread: inactive everywhere
        self.assertNotIn("temporary legacy hint",
                         [r["text"] for r in a["active"]])
        # expired inactive even in its thread
        self.assertNotIn("old visa code window",
                         [r["text"] for r in a["active"]])

    def test_confidence_consumer_ranking_and_prompt(self):
        ctx = app.memory_context(ME, thread_id="chat-A", now=NOW)
        texts = [r["text"] for r in ctx["facts"]]
        # taught (0.95) before medium (0.75) before low (0.6/0.5)
        self.assertLess(texts.index("quokka vet is on Tuesdays"),
                        texts.index("observed market opens early"))
        self.assertLess(texts.index("observed market opens early"),
                        texts.index("inferred likes storms"))
        by = {r["text"]: r for r in ctx["facts"]}
        self.assertIn("verify before relying",
                      by["legacy bare fact about zebras"]["prompt"])
        self.assertIn("do not state as certain",
                      by["inferred likes storms"]["prompt"])
        self.assertIn("hedge if relying",
                      by["observed market opens early"]["prompt"])
        self.assertIn("this chat only",
                      by["temporary hotel code hint"]["prompt"])
        self.assertEqual(ctx["confidence_bands"],
                         {"high": 2, "medium": 1, "low": 2})
        self.assertEqual(set(ctx["low_confidence"]),
                         {"legacy bare fact about zebras",
                          "inferred likes storms"})
        # other thread: no temporary fact in brain context
        ctx_b = app.memory_context(ME, thread_id="chat-B", now=NOW)
        self.assertNotIn("temporary hotel code hint",
                         [r["text"] for r in ctx_b["facts"]])

    def test_surface_text_count_why_thread_aware(self):
        t_a = app._memory_text(ME, "chat-A")
        self.assertIn("temporary hotel code hint", t_a)
        self.assertIn("this chat only", t_a)
        self.assertIn("low confidence — I'll verify", t_a)
        t_b = app._memory_text(ME, "chat-B")
        self.assertIn("[not used: temporary] temporary hotel code hint",
                      t_b)
        self.assertIn("other chat only", t_b)
        self.assertEqual(app._memory_count(ME, "chat-A"),
                         app._memory_count(ME, "chat-B") + 1)
        hits = app._why_used_text(ME, "hotel code", "chat-A")
        self.assertIn("I use it because", hits[0])
        self.assertIn("this chat only", hits[0])
        hits = app._why_used_text(ME, "hotel code", "chat-B")
        self.assertIn("do NOT use it (temporary, scoped to another chat",
                      hits[0])
        hits = app._why_used_text(ME, "zebras", "chat-A")
        self.assertIn("policy: verify_before_relying", hits[0])

    def test_brief_consumes_confidence(self):
        b = app.frontier_brief(ME, now=NOW)
        self.assertEqual(b["memory_confidence"],
                         {"high": 1, "medium": 1, "low": 2})
        self.assertIn("legacy bare fact about zebras",
                      b["memory_low_confidence"])
        self.assertIn("low-confidence", app._brief_reply(ME))

    def test_chat_temporary_scoped_to_thread(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("my name is Zed")["state"]["session"]
        r = app.chat("remember temporarily that hotel hint is mango",
                     sid)["reply"]
        self.assertIn("this chat only", r)
        # same thread: usable + visible as thread-scoped
        r = app.chat("what do you know about me", sid)["reply"]
        self.assertIn("hotel hint is mango", r)
        self.assertIn("this chat only", r)
        self.assertNotIn("[not used: temporary] hotel hint", r)
        r = app.chat("why did you use hotel hint", sid)["reply"]
        self.assertIn("this chat only", r)
        # a different chat thread in the same home: excluded
        st = app.chats_action("new", sid)
        other = st["active_chat"]
        r = app.chat("what do you know about me", sid,
                     chat_id=other)["reply"]
        self.assertIn("[not used: temporary]", r)
        self.assertIn("other chat only", r)

if __name__ == "__main__":
    unittest.main()
