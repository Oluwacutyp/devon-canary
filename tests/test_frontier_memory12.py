"""frontier-memory12: exact-id memory correct/edit.

Generic mechanism, unseen values: a stored fact or identity row
can be corrected in place by its exact mem- id (chat, /api/memory
control_correct, Memory page prompt), with was->now supersede
provenance in fact_history; paused rows stay paused, expired /
superseded rows revive as the corrected value, temporary scope is
kept; empty / unchanged / secret-shaped / duplicate-of-another-row
corrections and derived/unknown refs change nothing and never echo
a secret."""
import copy, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

def me_with():
    return {"identity": {"city": "Quokka Bay", "name": "Zed"},
            "identity_meta": {"city": {"source": "taught",
                                       "corroborations": 2,
                                       "contradictions": 1},
                              "planet": {"source": "taught",
                                         "superseded": True,
                                         "superseded_value": "Vesper",
                                         "superseded_at": "2026-12-01 09:00 UTC",
                                         "contradictions": 1}},
            "identity_since": {}, "fact_history": [],
            "facts": [
                {"text": "rent is due on the 3rd", "t": "2026-12-01 09:00 UTC",
                 "source": "taught", "confidence": 0.95,
                 "corroborations": 3, "contradictions": 1},
                {"text": "gym code rotates weekly", "source": "inferred",
                 "confidence": 0.6, "superseded": True,
                 "superseded_at": "2026-12-02 09:00 UTC"},
                {"text": "visa interview soon", "source": "taught",
                 "expires": "2020-01-01"},
                {"text": "call mum after standup", "source": "taught",
                 "temporary": True, "thread_id": "chat-B"},
                {"text": "water the fern on Fridays", "source": "taught",
                 "paused": True},
                'legacy "quoted" fact'],
            "tasks": [], "reminders": [], "settings": {},
            "chats": [{"id": "chat-A"}, {"id": "chat-B"}]}

def row_for(ctl, needle):
    hits = [r for r in ctl["rows"] if needle in r["label"]]
    assert len(hits) == 1, (needle, ctl["rows"])
    return hits[0]

class FrontierMemory12(unittest.TestCase):
    def test_correct_option_on_rows_not_derived(self):
        me = me_with()
        ctl = app.memory_controls(me, thread_id="chat-A")
        for needle in ("rent is due", "gym code", "visa interview",
                       "call mum", "water the fern", "city", "planet"):
            self.assertIn("correct", row_for(ctl, needle)["options"],
                          needle)
        self.assertEqual(ctl["version"], "memory-controls-v2")
        st = app.memory_controls_status()
        self.assertEqual(st["version"], "memory-controls-v2")
        self.assertTrue(st["correct"])
        self.assertFalse(st["live"])

    def test_correct_fact_in_place_with_provenance(self):
        me = me_with()
        rent = row_for(app.memory_controls(me, thread_id="chat-A"),
                       "rent is due")
        out = app.memory_control(me, rent["id"], "correct",
                                 text="rent is due on the 5th",
                                 thread_id="chat-A")
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["previous_id"], rent["id"])
        self.assertNotEqual(out["row"]["id"], rent["id"])  # text-keyed
        self.assertEqual(out["row"]["label"], "rent is due on the 5th")
        self.assertTrue(out["row"]["active"])
        texts = [app._fact_text(f) for f in me["facts"]]
        self.assertIn("rent is due on the 5th", texts)
        self.assertNotIn("rent is due on the 3rd", texts)
        self.assertEqual(len(texts), 6)  # edited, not appended
        fact = [f for f in me["facts"]
                if isinstance(f, dict) and "5th" in f["text"]][0]
        self.assertEqual(fact["source"], "correction")
        self.assertEqual(fact["superseded_from"], "rent is due on the 3rd")
        self.assertEqual(fact["contradictions"], 0)
        self.assertTrue(fact.get("corrected_at"))
        hist = [h for h in me["fact_history"]
                if h.get("reason") == "corrected"]
        self.assertEqual(len(hist), 1)
        self.assertEqual(hist[0]["was"], "rent is due on the 3rd")
        self.assertEqual(hist[0]["now"], "rent is due on the 5th")
        # old id no longer resolves to anything
        out2 = app.memory_control(me, rent["id"], "forget",
                                  thread_id="chat-A")
        self.assertFalse(out2["ok"])

    def test_correct_identity_and_tombstone(self):
        me = me_with()
        city = row_for(app.memory_controls(me, thread_id="chat-A"), "city")
        out = app.memory_control(me, city["id"], "correct",
                                 text="Harbour Town", thread_id="chat-A")
        self.assertTrue(out["ok"], out)
        self.assertEqual(me["identity"]["city"], "Harbour Town")
        self.assertEqual(out["row"]["id"], city["id"])  # field-keyed
        meta = me["identity_meta"]["city"]
        self.assertEqual(meta["source"], "correction")
        self.assertEqual(meta["superseded_from"], "Quokka Bay")
        self.assertEqual(meta["contradictions"], 0)
        hist = [h for h in me["fact_history"]
                if h.get("field") == "city"
                and h.get("reason") == "corrected"]
        self.assertEqual((hist[0]["was"], hist[0]["now"]),
                         ("Quokka Bay", "Harbour Town"))
        # correcting a tombstone revives the field with the new value
        planet = row_for(app.memory_controls(me, thread_id="chat-A"),
                         "planet")
        out = app.memory_control(me, planet["id"], "correct",
                                 text="Kestrel", thread_id="chat-A")
        self.assertTrue(out["ok"], out)
        self.assertEqual(me["identity"]["planet"], "Kestrel")
        self.assertTrue(out["row"]["active"])

    def test_correct_keeps_pause_and_temporary_revives_inactive(self):
        me = me_with()
        fern = row_for(app.memory_controls(me, thread_id="chat-A"),
                       "water the fern")
        out = app.memory_control(me, fern["id"], "correct",
                                 text="water the fern on Sundays",
                                 thread_id="chat-A")
        self.assertTrue(out["ok"], out)
        self.assertFalse(out["row"]["active"])  # still paused
        self.assertEqual(out["row"]["excluded_reason"], "paused")
        mum = row_for(app.memory_controls(me, thread_id="chat-B"),
                      "call mum")
        out = app.memory_control(me, mum["id"], "correct",
                                 text="call mum after lunch",
                                 thread_id="chat-B")
        self.assertTrue(out["ok"], out)
        self.assertTrue(out["row"]["temporary"])  # scope kept
        self.assertTrue(out["row"]["active"])
        # superseded + expired revive as corrected value
        for needle, new in (("gym code", "gym code rotates monthly"),
                            ("visa interview", "visa interview done")):
            r = row_for(app.memory_controls(me, thread_id="chat-A"),
                        needle)
            out = app.memory_control(me, r["id"], "correct", text=new,
                                     thread_id="chat-A")
            self.assertTrue(out["ok"], out)
            self.assertTrue(out["row"]["active"], out)
        # global pause: edit lands, still nothing used
        app.memory_control(me, "", "pause_all")
        rent = row_for(app.memory_controls(me, thread_id="chat-A"),
                       "rent is due")
        out = app.memory_control(me, rent["id"], "correct",
                                 text="rent is due on the 7th",
                                 thread_id="chat-A")
        self.assertTrue(out["ok"], out)
        self.assertFalse(out["row"]["active"])
        self.assertEqual(app._memory_count(me, thread_id="chat-A"), 0)

    def test_refusals_change_nothing(self):
        me = me_with()
        snap = copy.deepcopy(me)
        rent = row_for(app.memory_controls(me, thread_id="chat-A"),
                       "rent is due")
        secret = "sk-" + "live-" + "1234567890abcdef"
        for text, why in (("", "empty"), ("   ", "empty"),
                          ("rent is due on the 3rd", "unchanged"),
                          ("api key is " + secret, "secret"),
                          ("gym code rotates weekly", "duplicate"),
                          ("x" * 501, "too_long")):
            out = app.memory_control(me, rent["id"], "correct",
                                     text=text, thread_id="chat-A")
            self.assertFalse(out["ok"], (why, out))
            self.assertNotIn(secret, repr(out))
        for ref in ("mem-nope", "all", "*", "rent"):
            out = app.memory_control(me, ref, "correct",
                                     text="something else",
                                     thread_id="chat-A")
            self.assertFalse(out["ok"], ref)
        self.assertEqual(me["facts"], snap["facts"])
        self.assertEqual(me["identity"], snap["identity"])
        self.assertEqual(me["fact_history"], snap["fact_history"])
        self.assertNotIn(secret, repr(me))

    def test_secret_old_value_redacted_in_provenance(self):
        me = me_with()
        secret = "sk-" + "live-" + "1234567890abcdef"
        me["facts"].append({"text": "api key is " + secret,
                            "source": "taught"})
        ctl = app.memory_controls(me)
        row = [r for r in ctl["rows"]
               if "correct" in r["options"]
               and secret not in r["label"]
               and r["kind"] == "fact"][-1]
        out = app.memory_control(me, row["id"], "correct",
                                 text="api key lives in the vault")
        self.assertTrue(out["ok"], out)
        self.assertNotIn(secret, repr(me["fact_history"]))
        fact = [f for f in me["facts"]
                if isinstance(f, dict) and "vault" in f["text"]][0]
        self.assertEqual(fact["superseded_from"], "[redacted]")

    def test_chat_and_api_doors(self):
        me = me_with()
        rent = row_for(app.memory_controls(me), "rent is due")
        msg = "correct memory " + rent["id"] + " to Rent is due on the 9th"
        out = app.delegate_chat(me, msg, msg.lower())
        self.assertIsNotNone(out)
        self.assertIn("Corrected", out[0])
        self.assertIn("Rent is due on the 9th", out[0])  # case kept
        city = row_for(app.memory_controls(me), "city")
        msg = "edit memory " + city["id"] + ": Harbour Town"
        out = app.delegate_chat(me, msg, msg.lower())
        self.assertIn("Corrected", out[0])
        self.assertEqual(me["identity"]["city"], "Harbour Town")
        out = app.delegate_chat(
            me, "correct memory mem-nope to whatever",
            "correct memory mem-nope to whatever")
        self.assertIn("nothing changed", out[0].lower())
        # controls text names the correct door
        out = app.delegate_chat(me, "memory controls", "memory controls")
        self.assertIn("correct memory", out[0])

    def test_ui_anchors(self):
        shell = app._HTML_SHELL
        self.assertIn("data-memctl", shell)
        self.assertIn("memory-controls-v2", shell)
        self.assertIn("Correct this memory", shell)

if __name__ == "__main__":
    unittest.main()
