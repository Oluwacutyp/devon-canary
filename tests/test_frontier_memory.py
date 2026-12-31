"""frontier2: memory provenance/confidence/expiry/why-used/temporary.
Generic mechanism, unseen facts: taught vs legacy vs inferred
confidence, expired + temporary excluded from active recall/count,
why-used explains use and non-use, directive parsing for any text."""
import os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime(2026, 12, 31, 9, 0)
ME = {"identity": {"name": "Zed"},
      "facts": [
          {"text": "quokka vet is on Tuesdays", "t": "2026-12-01 09:00 UTC",
           "source": "taught", "why": "you asked me to remember it"},
          "legacy bare fact about zebras",
          {"text": "inferred likes storms", "source": "inferred"},
          {"text": "old visa code window", "source": "taught",
           "expires": "2026-01-01"},
          {"text": "temporary hotel code hint", "source": "taught",
           "temporary": True},
          {"text": "future permit renewal", "source": "taught",
           "expires": "2027-06-01"}]}

class FrontierMemory(unittest.TestCase):
    def test_provenance_confidence_expiry_temporary(self):
        p = app.memory_provenance(ME, now=NOW)
        self.assertEqual(p["counts"], {"active": 4, "inactive": 2})
        by = {r["text"]: r for r in p["active"] + p["inactive"]}
        self.assertEqual(by["quokka vet is on Tuesdays"]["confidence"], 0.95)
        self.assertEqual(by["legacy bare fact about zebras"]["confidence"], 0.5)
        self.assertEqual(by["inferred likes storms"]["confidence"], 0.6)
        self.assertTrue(by["old visa code window"]["expired"])
        self.assertEqual(by["old visa code window"]["excluded_reason"], "expired")
        self.assertEqual(by["temporary hotel code hint"]["excluded_reason"],
                         "temporary")
        self.assertTrue(by["future permit renewal"]["active"])
        self.assertEqual(by["future permit renewal"]["expires"], "2027-06-01")
    def test_surface_and_text_exclude_inactive(self):
        s = app._memory_surface(ME)
        texts = [r["text"] for r in s["facts"]]
        self.assertNotIn("old visa code window", texts)
        self.assertNotIn("temporary hotel code hint", texts)
        self.assertEqual(len(s["inactive_facts"]), 2)
        t = app._memory_text(ME)
        self.assertIn("confidence 0.95", t)
        self.assertIn("[not used: expired]", t)
        self.assertIn("[not used: temporary]", t)
    def test_why_used_and_not_used(self):
        hits = app._why_used_text(ME, "quokka")
        self.assertIn("I use it because", hits[0])
        hits = app._why_used_text(ME, "hotel code")
        self.assertIn("do NOT use it (temporary;", hits[0])
    def test_directive_parsing_generic(self):
        d = app.parse_memory_directive("passport photo is in drawer until 2027-02-03", NOW)
        self.assertEqual(d, {"text": "passport photo is in drawer",
                             "expires": "2027-02-03", "temporary": False})
        d = app.parse_memory_directive("gate hint is blue for 5 days", NOW)
        self.assertEqual(d["expires"], "2027-01-05")
        d = app.parse_memory_directive("temporarily, wifi hint is mango", NOW)
        self.assertTrue(d["temporary"])
        self.assertEqual(d["text"], "wifi hint is mango")
        d = app.parse_memory_directive("plain fact stays", NOW)
        self.assertEqual(d, {"text": "plain fact stays", "expires": None,
                             "temporary": False})
    def test_chat_remember_expiry_and_why(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("my name is Zed")["state"]["session"]
        r = app.chat("remember that quokka vet is on Tuesdays until 2027-03-04",
                     sid)["reply"]
        self.assertIn("expires 2027-03-04", r)
        r = app.chat("why did you use quokka vet", sid)["reply"]
        self.assertIn("confidence 0.95", r)
        self.assertIn("expires 2027-03-04", r)
        r = app.chat("remember temporarily that hotel hint is mango",
                     sid)["reply"]
        self.assertIn("temporary", r)
        # frontier-memory2: temporary is thread-scoped -- usable in
        # its originating chat, excluded from other chats (covered
        # in test_frontier_memory2.py).
        r = app.chat("what do you know about me", sid)["reply"]
        self.assertIn("this chat only", r)
        self.assertNotIn("[not used: temporary] hotel hint", r)

if __name__ == "__main__":
    unittest.main()
