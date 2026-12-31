"""frontier-memory11: memory controls UX.

Generic mechanism, unseen values: every identity/fact row (active
and inactive) gets a stable exact id + state-appropriate options
(pause/resume/forget/restore/confirm/expire/make-long-term);
global pause excludes memory from recall/count/derived without
deleting; chat + /api/memory + Memory page all drive the same
door; unknown/ambiguous/bulk refs change nothing; secret-shaped
rows never render their value in controls."""
import copy, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

def me_with():
    return {"identity": {"city": "Quokka Bay", "name": "Zed"},
            "identity_meta": {"city": {"source": "taught",
                                       "corroborations": 1},
                              "planet": {"source": "taught",
                                         "superseded": True,
                                         "superseded_value": "Vesper",
                                         "superseded_at": "2026-12-01 09:00 UTC",
                                         "contradictions": 1}},
            "identity_since": {}, "fact_history": [],
            "facts": [
                {"text": "rent is due on the 3rd", "t": "2026-12-01 09:00 UTC",
                 "source": "taught", "confidence": 0.95},
                {"text": "gym code rotates weekly", "source": "inferred",
                 "confidence": 0.6, "superseded": True,
                 "superseded_at": "2026-12-02 09:00 UTC"},
                {"text": "visa interview soon", "source": "taught",
                 "expires": "2020-01-01"},
                {"text": "call mum after standup", "source": "taught",
                 "temporary": True, "thread_id": "chat-B"},
                'legacy "quoted" fact'],
            "tasks": [], "reminders": [], "settings": {},
            "chats": [{"id": "chat-A"}, {"id": "chat-B"}]}

def row_for(ctl, needle):
    hits = [r for r in ctl["rows"] if needle in r["label"]]
    assert len(hits) == 1, (needle, ctl["rows"])
    return hits[0]

class FrontierMemory11(unittest.TestCase):
    def test_controls_cover_active_and_inactive_with_options(self):
        me = me_with()
        ctl = app.memory_controls(me, thread_id="chat-A")
        self.assertFalse(ctl["paused"]); self.assertFalse(ctl["live"])
        rent = row_for(ctl, "rent is due")
        self.assertTrue(rent["active"])
        for opt in ("pause", "forget", "confirm", "expire"):
            self.assertIn(opt, rent["options"])
        gym = row_for(ctl, "gym code")
        self.assertFalse(gym["active"])
        self.assertEqual(gym["excluded_reason"], "contradicted")
        self.assertIn("restore", gym["options"])
        visa = row_for(ctl, "visa interview")
        self.assertIn("restore", visa["options"])  # expired -> revive
        mum = row_for(ctl, "call mum")
        self.assertIn("make_long_term", mum["options"])
        city = row_for(ctl, "city")
        self.assertEqual(city["kind"], "identity")
        self.assertIn("forget", city["options"])
        planet = row_for(ctl, "planet")
        self.assertFalse(planet["active"])
        self.assertIn("restore", planet["options"])
        # ids stable across calls, unique
        ids = [r["id"] for r in ctl["rows"]]
        self.assertEqual(len(ids), len(set(ids)))
        again = app.memory_controls(me, thread_id="chat-A")
        self.assertEqual(ids, [r["id"] for r in again["rows"]])
        # query filter
        q = app.memory_controls(me, query="rent")
        self.assertEqual([r["label"] for r in q["rows"]],
                         ["rent is due on the 3rd"])
        # surface carries controls
        surf = app._memory_surface(me, "chat-A")
        self.assertIn("controls", surf)
        self.assertEqual(surf["controls"]["counts"]["total"], len(ids))

    def test_pause_resume_row_excludes_everywhere(self):
        me = me_with()
        ctl = app.memory_controls(me, thread_id="chat-A")
        rent = row_for(ctl, "rent is due")
        before = app._memory_count(me, thread_id="chat-A")
        out = app.memory_control(me, rent["id"], "pause",
                                 thread_id="chat-A")
        self.assertTrue(out["ok"])
        prov = app.memory_provenance(me, thread_id="chat-A")
        self.assertNotIn("rent is due on the 3rd",
                         [r["text"] for r in prov["active"]])
        paused = [r for r in prov["inactive"]
                  if r["text"] == "rent is due on the 3rd"]
        self.assertEqual(paused[0]["excluded_reason"], "paused")
        self.assertEqual(app._memory_count(me, thread_id="chat-A"),
                         before - 1)
        out = app.memory_control(me, rent["id"], "resume",
                                 thread_id="chat-A")
        self.assertTrue(out["ok"])
        self.assertEqual(app._memory_count(me, thread_id="chat-A"), before)

    def test_forget_restore_confirm_expire_long_term(self):
        me = me_with()
        ctl = app.memory_controls(me, thread_id="chat-A")
        # restore superseded + expired
        for needle in ("gym code", "visa interview"):
            r = row_for(ctl, needle)
            out = app.memory_control(me, r["id"], "restore",
                                     thread_id="chat-A")
            self.assertTrue(out["ok"], out)
            self.assertTrue(out["row"]["active"], out)
        # make temporary long-term: active in chat-A now
        mum = row_for(app.memory_controls(me, thread_id="chat-A"),
                      "call mum")
        out = app.memory_control(me, mum["id"], "make_long_term",
                                 thread_id="chat-A")
        self.assertTrue(out["ok"] and out["row"]["active"])
        # confirm corroborates
        rent = row_for(app.memory_controls(me, thread_id="chat-A"),
                       "rent is due")
        out = app.memory_control(me, rent["id"], "confirm",
                                 thread_id="chat-A")
        self.assertTrue(out["ok"])
        fact = [f for f in me["facts"]
                if isinstance(f, dict) and "rent" in f["text"]][0]
        self.assertGreaterEqual(fact.get("corroborations", 0), 1)
        # expire in N days sets a future expiry, still active
        out = app.memory_control(me, rent["id"], "expire",
                                 days=30, thread_id="chat-A")
        self.assertTrue(out["ok"] and out["row"]["expires"])
        self.assertTrue(out["row"]["active"])
        # forget exact row only; identity forget purges field+meta
        legacy = row_for(app.memory_controls(me, thread_id="chat-A"),
                         "legacy")
        out = app.memory_control(me, legacy["id"], "forget",
                                 thread_id="chat-A")
        self.assertTrue(out["ok"])
        self.assertNotIn('legacy "quoted" fact',
                         [app._fact_text(f) for f in me["facts"]])
        city = row_for(app.memory_controls(me, thread_id="chat-A"),
                       "city")
        out = app.memory_control(me, city["id"], "forget",
                                 thread_id="chat-A")
        self.assertTrue(out["ok"])
        self.assertNotIn("city", me["identity"])
        # restore identity tombstone
        planet = row_for(app.memory_controls(me, thread_id="chat-A"),
                         "planet")
        out = app.memory_control(me, planet["id"], "restore",
                                 thread_id="chat-A")
        self.assertTrue(out["ok"], out)
        self.assertEqual(me["identity"].get("planet"), "Vesper")

    def test_global_pause_excludes_without_deleting(self):
        me = me_with()
        n_facts = len(me["facts"])
        out = app.memory_control(me, "", "pause_all")
        self.assertTrue(out["ok"])
        ctl = app.memory_controls(me, thread_id="chat-A")
        self.assertTrue(ctl["paused"])
        self.assertEqual(ctl["counts"]["active"], 0)
        self.assertEqual(app._memory_count(me, thread_id="chat-A"), 0)
        self.assertEqual(app.active_identity(me, thread_id="chat-A"), {})
        self.assertEqual(len(me["facts"]), n_facts)  # nothing deleted
        out = app.memory_control(me, "", "resume_all")
        self.assertTrue(out["ok"])
        self.assertGreater(app._memory_count(me, thread_id="chat-A"), 0)
        # persists through sanitize, junk does not pause
        me["memory_paused"] = True
        self.assertTrue(app._sanitize_me(me).get("memory_paused"))
        me["memory_paused"] = "yes please"
        self.assertFalse(app._sanitize_me(me).get("memory_paused"))

    def test_unknown_bulk_and_wrong_option_change_nothing(self):
        me = me_with()
        snap = copy.deepcopy(me)
        for ref, act in (("mem-nope", "forget"), ("all", "forget"),
                         ("*", "pause"), ("rent", "forget")):
            out = app.memory_control(me, ref, act, thread_id="chat-A")
            self.assertFalse(out["ok"], (ref, act, out))
        rent = row_for(app.memory_controls(me, thread_id="chat-A"),
                       "rent is due")
        out = app.memory_control(me, rent["id"], "restore",
                                 thread_id="chat-A")
        self.assertFalse(out["ok"])  # active row cannot restore
        out = app.memory_control(me, rent["id"], "expire", days=0,
                                 thread_id="chat-A")
        self.assertFalse(out["ok"])
        self.assertEqual(me["facts"], snap["facts"])
        self.assertEqual(me["identity"], snap["identity"])

    def test_chat_door(self):
        me = me_with()
        out = app.delegate_chat(me, "memory controls", "memory controls")
        self.assertIsNotNone(out)
        text, kind = out
        self.assertIn("rent is due", text)
        self.assertIn("pause memory", text)
        rent = row_for(app.memory_controls(me), "rent is due")
        out = app.delegate_chat(
            me, "pause memory " + rent["id"],
            "pause memory " + rent["id"])
        self.assertIn("Paused", out[0])
        out = app.delegate_chat(me, "pause all memory",
                                "pause all memory")
        self.assertIn("paused", out[0].lower())
        self.assertTrue(me.get("memory_paused"))
        out = app.delegate_chat(me, "resume all memory",
                                "resume all memory")
        self.assertFalse(me.get("memory_paused"))
        out = app.delegate_chat(me, "forget memory mem-nope",
                                "forget memory mem-nope")
        self.assertIn("nothing changed", out[0].lower())

    def test_secret_rows_never_render_value(self):
        me = me_with()
        me["facts"].append({"text": "api key is " + "sk-" + "live-" + "1234567890abcdef",
                            "source": "taught"})
        ctl = app.memory_controls(me)
        blob = repr(ctl)
        self.assertNotIn("sk-" + "live-" + "1234567890abcdef", blob)

    def test_ui_and_status_anchors(self):
        shell = app._HTML_SHELL
        self.assertIn("data-memctl", shell)
        self.assertIn("memory-controls-v2", shell)
        self.assertNotIn('data-delfact="\'', shell)
        st = app.memory_controls_status()
        self.assertEqual(st["version"], "memory-controls-v2")
        self.assertFalse(st["live"])
        self.assertFalse(st["bulk_forget"])

if __name__ == "__main__":
    unittest.main()
