"""frontier-memory3: chat-delete purge + corroboration/decay.

Generic mechanism, unseen facts: deleting a chat purges exactly
its thread-scoped facts; corroboration raises effective
confidence with diminishing returns, contradiction lowers it,
age decays it by source half-life after a grace period, and
duplicate remember / confirm / that's-wrong directives wire it
end-to-end in chat."""
import copy, os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime(2026, 12, 31, 9, 0)

def me_with(facts):
    return {"identity": {"name": "Zed"}, "tasks": [],
            "reminders": [], "facts": copy.deepcopy(facts)}

class FrontierMemory3(unittest.TestCase):
    def test_purge_only_deleted_thread(self):
        me = me_with([
            {"text": "dock code hint alpha", "source": "taught",
             "temporary": True, "thread_id": "chat-A"},
            {"text": "dock code hint beta", "source": "taught",
             "temporary": True, "thread_id": "chat-B"},
            {"text": "long term quokka fact", "source": "taught",
             "thread_id": "chat-A"},
            {"text": "legacy temporary hint", "source": "taught",
             "temporary": True}])
        purged = app.purge_thread_facts(me, "chat-A")
        self.assertEqual(purged, ["dock code hint alpha"])
        texts = [app._fact_text(f) for f in me["facts"]]
        self.assertEqual(texts, ["dock code hint beta",
                                 "long term quokka fact",
                                 "legacy temporary hint"])
        # idempotent / unknown chat / blank id purge nothing
        self.assertEqual(app.purge_thread_facts(me, "chat-A"), [])
        self.assertEqual(app.purge_thread_facts(me, ""), [])
        self.assertEqual(len(me["facts"]), 3)

    def test_corroboration_and_contradiction_math(self):
        f = {"text": "inferred likes storms", "source": "inferred"}
        base, d = app._fact_effective_confidence(f, NOW)
        self.assertAlmostEqual(base, 0.6)
        self.assertEqual((d["corroborations"], d["contradictions"]),
                         (0, 0))
        f2 = dict(f, corroborations=2)
        c2, _ = app._fact_effective_confidence(f2, NOW)
        self.assertGreater(c2, base)
        self.assertLess(c2, 1.0)
        # diminishing: 10 confirmations still below 1, above 2
        c10, _ = app._fact_effective_confidence(
            dict(f, corroborations=10), NOW)
        self.assertGreater(c10, c2); self.assertLess(c10, 1.0)
        # contradiction lowers, and can outweigh corroboration
        cx, _ = app._fact_effective_confidence(
            dict(f, contradictions=1), NOW)
        self.assertLess(cx, base)
        cmix, _ = app._fact_effective_confidence(
            dict(f, corroborations=1, contradictions=3), NOW)
        self.assertLess(cmix, base)
        # forged huge counts are bounded, never crash / exceed 1
        ch, dh = app._fact_effective_confidence(
            dict(f, corroborations=10**9, contradictions="many"), NOW)
        self.assertLessEqual(ch, 1.0)
        self.assertEqual(dh["contradictions"], 0)

    def test_decay_by_age_and_source(self):
        fresh = {"text": "inferred fresh", "source": "inferred",
                 "t": "2026-12-20 09:00 UTC"}
        old_inf = {"text": "inferred old", "source": "inferred",
                   "t": "2025-01-01 09:00 UTC"}
        old_taught = {"text": "taught old", "source": "taught",
                      "t": "2025-01-01 09:00 UTC"}
        cf, df = app._fact_effective_confidence(fresh, NOW)
        self.assertAlmostEqual(cf, 0.6)  # inside grace: no decay
        self.assertFalse(df["decayed"])
        co, do = app._fact_effective_confidence(old_inf, NOW)
        self.assertLess(co, 0.3); self.assertTrue(do["decayed"])
        self.assertGreater(do["age_days"], 700)
        ct, _ = app._fact_effective_confidence(old_taught, NOW)
        # taught decays slowest: still medium/high after ~2 years
        self.assertGreater(ct, 0.6)
        self.assertGreater(ct, co)
        # no timestamp: no invented decay
        cn, dn = app._fact_effective_confidence(
            {"text": "x", "source": "inferred"}, NOW)
        self.assertAlmostEqual(cn, 0.6)
        self.assertIsNone(dn["age_days"])
        # row surface carries effective + detail, band follows it
        row = app._fact_row(old_inf, NOW)
        self.assertEqual(row["confidence_band"], "low")
        self.assertEqual(row["use_policy"], "verify_before_relying")
        self.assertAlmostEqual(row["base_confidence"], 0.6)
        # corroboration refreshes: confirmed old fact decays less
        cc, _ = app._fact_effective_confidence(
            dict(old_inf, corroborations=3), NOW)
        self.assertGreater(cc, co)

    def test_corroborate_fact_mutates_and_scopes(self):
        me = me_with([
            "bare legacy zebra fact",
            {"text": "shared hint", "source": "taught",
             "temporary": True, "thread_id": "chat-A"},
            {"text": "shared hint", "source": "taught",
             "temporary": True, "thread_id": "chat-B"}])
        row = app.corroborate_fact(me, "bare legacy zebra fact",
                                   now=NOW)
        self.assertEqual(row["corroborations"], 1)
        self.assertGreater(row["confidence"], 0.5)
        self.assertIsInstance(me["facts"][0], dict)
        row = app.corroborate_fact(me, "shared hint",
                                   thread_id="chat-B", now=NOW)
        self.assertEqual(row["thread_id"], "chat-B")
        self.assertEqual(me["facts"][1].get("corroborations", 0), 0)
        self.assertEqual(me["facts"][2]["corroborations"], 1)
        row = app.corroborate_fact(me, "shared hint", "contradict",
                                   thread_id="chat-B", now=NOW)
        self.assertEqual(row["contradictions"], 1)
        # unknown / ambiguous substring: nothing mutated
        self.assertIsNone(app.corroborate_fact(me, "no such fact"))
        self.assertIsNone(app.corroborate_fact(me, "hint"))

    def test_chat_delete_purges_and_directives(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("my name is Zed")["state"]["session"]
        app.chat("remember temporarily that dock hint is mango", sid)
        app.chat("remember that quokka vet is on Tuesdays", sid)
        # duplicate remember corroborates instead of no-op
        r = app.chat("remember that quokka vet is on Tuesdays",
                     sid)["reply"]
        self.assertIn("confirmed again", r)
        self.assertIn("confidence now", r)
        # explicit confirm / contradict
        r = app.chat("confirm that quokka vet is on Tuesdays",
                     sid)["reply"]
        self.assertIn("Confirmation recorded", r)
        self.assertIn("confirmed 2x", r)
        r = app.chat("that's wrong: quokka vet is on Tuesdays",
                     sid)["reply"]
        self.assertIn("Contradiction recorded", r)
        self.assertIn("contradicted 1x", r)
        # delete the originating chat: thread fact purged, long-term kept
        st = app.chats_action("new", sid)
        other = st["active_chat"]
        chats = st["chats"]
        first = next(c["id"] for c in chats if c["id"] != other)
        st = app.chats_action("delete", sid, chat_id=first)
        self.assertEqual(st.get("purged_thread_facts"),
                         ["that dock hint is mango"])
        r = app.chat("what do you know about me", sid,
                     chat_id=other)["reply"]
        self.assertNotIn("dock hint is mango", r)
        self.assertIn("quokka vet is on Tuesdays", r)

if __name__ == "__main__":
    unittest.main()
