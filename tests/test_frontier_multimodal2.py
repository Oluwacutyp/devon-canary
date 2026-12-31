"""frontier-multimodal2: continuous low-fps streaming.

Multimodal1 was frame-per-Ask only. Streaming must need its
own consent, stay rate/budget/duration capped, coalesce an
unchanged view, analyse a watch question only on change,
barge in on the in-memory latest frame, and never earn live
from local evidence. Unseen values throughout."""
import base64, json, os, struct, sys, tempfile, unittest, zlib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = 1_800_100_000.0

def png(w=64, h=48, rgb=(20, 120, 200)):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))

def frame(raw=None, source="camera"):
    return {"source": source, "mime": "image/png",
            "data_b64": base64.b64encode(raw or png()).decode()}

class FrontierMultimodal2(unittest.TestCase):
    def setUp(self):
        app._MM_ANALYZERS[:] = []
        app._MM_STREAM_CACHE.clear()
        self.calls = []
        def analyze(me, sess, question, raw, mime, transcript):
            self.calls.append((question, len(raw or b"")))
            return {"reply": "stream sees quokka-teal. " + question,
                    "model": "local-test"}
        app.register_multimodal_analyzer("local-test", analyze)
        out = app.multimodal_action(
            "start", "", "", {"sources": ["camera", "text"],
                              "consent": {"camera": True,
                                          "text": True}}, now=NOW)
        self.sid = out["session"]
        self.mmid = out["multimodal"]["id"]
        self.assertEqual(out["multimodal"]["stream"]["state"], "off")
        self.assertFalse(out["multimodal"]["session_live"])

    def tearDown(self):
        app._MM_ANALYZERS[:] = []
        app._MM_STREAM_CACHE.clear()

    def act(self, action, payload=None, now=NOW):
        p = dict(payload or {})
        p.setdefault("session_id", self.mmid)
        return app.multimodal_action(action, self.sid, "", p,
                                     now=now)

    def stream(self, now=NOW, **kw):
        p = {"consent": {"streaming": True}, "fps": 1.0}
        p.update(kw)
        return self.act("stream_start", p, now=now)

    def test_stream_consent_source_and_caps_required(self):
        with self.assertRaisesRegex(ValueError, "stream_frame|streaming"):
            self.act("stream_frame", {"seq": 1, "frame": frame()})
        for bad in ({}, {"consent": {"streaming": "yes"}},
                    {"consent": {"streaming": True}, "fps": 5},
                    {"consent": {"streaming": True}, "fps": 0},
                    {"consent": {"streaming": True},
                     "max_frames": 0},
                    {"consent": {"streaming": True},
                     "max_seconds": 99999},
                    {"consent": {"streaming": True},
                     "watch_question": "x" * 501}):
            with self.assertRaises(ValueError):
                self.act("stream_start", bad)
        # image-only session cannot stream
        out = app.multimodal_action(
            "start", "", "", {"sources": ["image", "text"],
                              "consent": {"image": True,
                                          "text": True}}, now=NOW)
        with self.assertRaisesRegex(ValueError, "cannot stream"):
            app.multimodal_action(
                "stream_start", out["session"], "",
                {"session_id": out["multimodal"]["id"],
                 "consent": {"streaming": True}}, now=NOW)

    def test_stream_frame_cache_ephemeral_not_live(self):
        self.stream()
        out = self.act("stream_frame",
                       {"seq": 1, "frame": frame()}, now=NOW)
        self.assertFalse(out["coalesced"])
        self.assertEqual(out["multimodal"]["stream"]["frames"], 1)
        self.assertEqual(
            out["multimodal"]["stream"]["cache_age_seconds"], 0)
        self.assertFalse(out["multimodal"]["session_live"])
        self.assertFalse(out["live"])
        self.assertEqual(self.calls, [])  # no watch, no analysis
        blob = json.dumps(app.load_home())
        self.assertNotIn(base64.b64encode(png()).decode()[:80], blob)
        self.assertNotIn("data:image/png;base64", blob)

    def test_rate_limit_drops_then_accepts(self):
        self.stream()
        self.act("stream_frame", {"seq": 1, "frame": frame()},
                 now=NOW)
        dropped = self.act(
            "stream_frame",
            {"seq": 2, "frame": frame(png(rgb=(9, 9, 9)))},
            now=NOW + 0.2)
        self.assertTrue(dropped["dropped"])
        self.assertEqual(dropped["reason"], "rate_limited")
        self.assertEqual(
            dropped["multimodal"]["stream"]["dropped_rate"], 1)
        self.assertEqual(
            dropped["multimodal"]["stream"]["frames"], 1)
        ok = self.act("stream_frame",
                      {"seq": 3, "frame": frame(png(rgb=(9, 9, 9)))},
                      now=NOW + 1)
        self.assertFalse(ok["dropped"])
        self.assertEqual(ok["multimodal"]["stream"]["frames"], 2)

    def test_watch_coalesces_and_analyses_only_on_change(self):
        self.stream(watch_question="what changed?",
                    analyze_interval_s=10)
        out = self.act("stream_frame",
                       {"seq": 1, "frame": frame()}, now=NOW)
        self.assertTrue(out["watch"])
        self.assertIn("quokka-teal", out["reply"])
        self.assertEqual(out["multimodal"]["stream"]["analyzed"], 1)
        self.assertEqual(out["multimodal"]["receipts"], 1)
        same = self.act("stream_frame",
                        {"seq": 2, "frame": frame()}, now=NOW + 2)
        self.assertTrue(same["coalesced"])
        self.assertEqual(len(self.calls), 1)
        changed = self.act(
            "stream_frame",
            {"seq": 3, "frame": frame(png(rgb=(1, 200, 1)))},
            now=NOW + 4)
        self.assertFalse(changed["coalesced"])
        self.assertEqual(len(self.calls), 1)  # interval not due
        later = self.act(
            "stream_frame",
            {"seq": 4, "frame": frame(png(rgb=(200, 1, 1)))},
            now=NOW + 11)
        self.assertTrue(later["watch"])
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(later["multimodal"]["stream"]["analyzed"], 2)
        self.assertEqual(later["multimodal"]["receipts"], 2)
        self.assertFalse(later["multimodal"]["session_live"])

    def test_barge_in_ask_uses_latest_streamed_frame(self):
        self.stream()
        self.act("stream_frame", {"seq": 1, "frame": frame()},
                 now=NOW)
        out = self.act("ask", {"question": "what is that?"},
                       now=NOW + 2)
        self.assertTrue(out["streamed_frame"])
        self.assertEqual(out["stale_frame_seconds"], 2)
        self.assertIn("quokka-teal", out["reply"])
        self.assertGreater(self.calls[0][1], 100)
        # stale cache no longer barges in; refine names staleness
        out2 = self.act("ask", {"question": "still there?"},
                        now=NOW + 60)
        self.assertNotIn("streamed_frame", out2)
        self.assertEqual(out2["stale_frame_seconds"], 58)

    def test_pause_clears_cache_and_resume_does_not_restart(self):
        self.stream()
        self.act("stream_frame", {"seq": 1, "frame": frame()},
                 now=NOW)
        out = self.act("pause", now=NOW + 1)
        self.assertEqual(out["multimodal"]["stream"]["state"],
                         "paused")
        self.assertIsNone(
            out["multimodal"]["stream"]["cache_age_seconds"])
        self.act("resume", now=NOW + 2)
        with self.assertRaisesRegex(ValueError, "not active"):
            self.act("stream_frame",
                     {"seq": 2, "frame": frame()}, now=NOW + 3)
        with self.assertRaisesRegex(ValueError, "frame_required"):
            self.act("ask", {"question": "x"}, now=NOW + 3)
        self.stream(now=NOW + 4)
        ok = self.act("stream_frame",
                      {"seq": 2, "frame": frame()}, now=NOW + 4)
        self.assertEqual(ok["multimodal"]["stream"]["state"],
                         "active")

    def test_budget_and_duration_end_stream(self):
        self.stream(max_frames=2, max_seconds=300)
        self.act("stream_frame", {"seq": 1, "frame": frame()},
                 now=NOW)
        self.act("stream_frame",
                 {"seq": 2, "frame": frame(png(rgb=(3, 3, 3)))},
                 now=NOW + 1)
        out = self.act("stream_frame",
                       {"seq": 3, "frame": frame(png(rgb=(4, 4, 4)))},
                       now=NOW + 2)
        self.assertTrue(out["stream_ended"])
        self.assertEqual(out["multimodal"]["stream"]["state"],
                         "ended_budget")
        self.stream(now=NOW + 3, max_seconds=5)
        out = self.act("stream_frame",
                       {"seq": 4, "frame": frame(png(rgb=(5, 5, 5)))},
                       now=NOW + 9)
        self.assertTrue(out["stream_ended"])
        self.assertEqual(out["multimodal"]["stream"]["state"],
                         "ended_duration")

    def test_interrupt_discards_watch_and_invalidates_cache(self):
        self.stream(watch_question="watch it",
                    analyze_interval_s=5)
        def interrupting(me, sess, q, raw, mime, transcript):
            app.multimodal_action(
                "interrupt", self.sid, "",
                {"session_id": self.mmid}, now=NOW)
            return {"reply": "discard me"}
        app.register_multimodal_analyzer("local-test", interrupting)
        with self.assertRaisesRegex(ValueError, "interrupted"):
            self.act("stream_frame",
                     {"seq": 1, "frame": frame()}, now=NOW)
        st = self.act("status", now=NOW)["multimodal"]
        self.assertEqual(st["turns"], 0)
        self.assertEqual(st["generation"], 1)
        # pre-interrupt cached frame cannot barge in
        with self.assertRaisesRegex(ValueError, "frame_required"):
            self.act("ask", {"question": "x"}, now=NOW + 1)

    def test_stop_and_forged_stream_earn_nothing(self):
        self.stream()
        self.act("stream_frame", {"seq": 1, "frame": frame()},
                 now=NOW)
        out = self.act("stream_stop", now=NOW + 1)
        self.assertEqual(out["multimodal"]["stream"]["state"], "off")
        self.assertIsNone(
            out["multimodal"]["stream"]["cache_age_seconds"])
        with self.assertRaisesRegex(ValueError, "not active"):
            self.act("stream_frame",
                     {"seq": 2, "frame": frame()}, now=NOW + 2)
        # tampering with stream counters breaks the session HMAC
        home = app.load_home()
        scope = app.scope_of(self.sid, "")[0]
        me = app._me_of(home, scope)
        me["multimodal_session"]["stream"]["frames"] = 999
        me["multimodal_session"]["stream"]["state"] = "active"
        app.save_home(home)
        st = self.act("status", now=NOW + 2)["multimodal"]
        self.assertEqual(st["state"], "forged_or_invalid")
        self.assertFalse(st["session_live"])
        self.assertIn("multimodal_session", app._EXPORT_DROP)
        self.assertIn("multimodal_session", app._IMPORT_NEVER)

    def test_surfaces_and_ui(self):
        self.stream()
        reply, door = app.delegate_chat({}, "streaming status",
                                        "streaming status")
        self.assertEqual(door, "frontier.multimodal")
        self.assertIn("deployment live: false", reply)
        src = open(os.path.join(
            os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))), "app.py")).read()
        for needle in ('id="mmstream"', 'id="mmwatch"',
                       '"stream_frame"', '"stream_start"',
                       "consent:{streaming:true}",
                       "setInterval(mmStreamTick,2000)",
                       '"/api/multimodal": (720, 600)'):
            self.assertIn(needle, src)

if __name__ == "__main__":
    unittest.main()
