"""frontier-multimodal3: continuous audio listen/barge-in.

Audio was one-shot per Ask. Continuous audio must need its
own consent, coalesce silence, assemble chunks (header +
continuation) in memory only, endpoint utterances on
silence/final/max, barge in, and never earn live locally.
Unseen values throughout."""
import base64, json, os, struct, sys, tempfile, unittest, zlib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = 1_800_200_000.0

def wav(tag=b"a", n=240):
    return b"RIFF" + struct.pack("<I", n) + b"WAVE" + tag * n

def cont(tag=b"b", n=240):
    return tag * n

def chunk(raw, mime="audio/wav", source="microphone"):
    return {"source": source, "mime": mime,
            "data_b64": base64.b64encode(raw).decode()}

def png(rgb=(20, 120, 200)):
    def c(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff))
    ihdr = struct.pack(">IIBBBBB", 64, 48, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + bytes(rgb) * 64 for _ in range(48))
    return (b"\x89PNG\r\n\x1a\n" + c(b"IHDR", ihdr) +
            c(b"IDAT", zlib.compress(raw)) + c(b"IEND", b""))

class FrontierMultimodal3(unittest.TestCase):
    def setUp(self):
        app._MM_ANALYZERS[:] = []
        app._MM_STREAM_CACHE.clear()
        app._MM_AUDIO_CACHE.clear()
        self.calls = []
        self.heard = []
        def analyze(me, sess, question, raw, mime, transcript):
            self.calls.append((question, len(raw or b""), transcript))
            return {"reply": "heard quokka-violet. " + question,
                    "model": "local-test"}
        app.register_multimodal_analyzer("local-test", analyze)
        self.orig_transcribe = app.transcribe
        def fake_transcribe(raw, mime):
            self.heard.append((raw, mime))
            return "what is the violet quokka?"
        app.transcribe = fake_transcribe
        out = app.multimodal_action(
            "start", "", "", {"sources": ["microphone", "text"],
                              "consent": {"microphone": True,
                                          "text": True}}, now=NOW)
        self.sid = out["session"]
        self.mmid = out["multimodal"]["id"]
        self.assertEqual(
            out["multimodal"]["audio_stream"]["state"], "off")
        self.assertFalse(out["multimodal"]["session_live"])

    def tearDown(self):
        app._MM_ANALYZERS[:] = []
        app._MM_STREAM_CACHE.clear()
        app._MM_AUDIO_CACHE.clear()
        app.transcribe = self.orig_transcribe

    def act(self, action, payload=None, now=NOW):
        p = dict(payload or {})
        p.setdefault("session_id", self.mmid)
        return app.multimodal_action(action, self.sid, "", p,
                                     now=now)

    def listen(self, now=NOW, **kw):
        p = {"consent": {"audio_streaming": True}}
        p.update(kw)
        return self.act("audio_stream_start", p, now=now)

    def send(self, seq, raw, now, level=0.5, **kw):
        p = {"seq": seq, "audio": chunk(raw), "level": level,
             "duration_ms": 1000}
        p.update(kw)
        return self.act("audio_chunk", p, now=now)

    def test_consent_source_and_caps_required(self):
        with self.assertRaisesRegex(ValueError, "not active"):
            self.send(1, wav(), NOW)
        for bad in ({}, {"consent": {"audio_streaming": "yes"}},
                    {"consent": {"streaming": True}},
                    {"consent": {"audio_streaming": True},
                     "silence_ms": 10},
                    {"consent": {"audio_streaming": True},
                     "max_chunks": 0},
                    {"consent": {"audio_streaming": True},
                     "max_utterance_ms": 999999},
                    {"consent": {"audio_streaming": True},
                     "level_threshold": 2}):
            with self.assertRaises(ValueError):
                self.act("audio_stream_start", bad)
        # camera-only session: no silent consent widening
        out = app.multimodal_action(
            "start", "", "", {"sources": ["camera", "text"],
                              "consent": {"camera": True,
                                          "text": True}}, now=NOW)
        with self.assertRaisesRegex(ValueError, "microphone"):
            app.multimodal_action(
                "audio_stream_start", out["session"], "",
                {"session_id": out["multimodal"]["id"],
                 "consent": {"audio_streaming": True}}, now=NOW)
        # explicit microphone consent in the same action adds it
        ok = app.multimodal_action(
            "audio_stream_start", out["session"], "",
            {"session_id": out["multimodal"]["id"],
             "consent": {"audio_streaming": True,
                         "microphone": True}}, now=NOW)
        self.assertIn("microphone", ok["multimodal"]["sources"])
        self.assertEqual(
            ok["multimodal"]["audio_stream"]["state"], "active")

    def test_silence_endpoint_assembles_and_answers(self):
        self.listen()
        out = self.send(1, wav(b"a"), NOW, partial="what is")
        self.assertTrue(out["speaking"])
        self.assertEqual(out["partial"], "what is")
        out = self.send(2, cont(b"b"), NOW + 1)
        self.assertTrue(out["speaking"])
        self.assertEqual(self.heard, [])  # not endpointed yet
        out = self.send(3, cont(b"c"), NOW + 2, level=0.01)
        self.assertIn("quokka-violet", out["reply"])
        self.assertEqual(out["transcript"],
                         "what is the violet quokka?")
        self.assertEqual(out["utterance"]["endpoint_reason"],
                         "silence")
        self.assertEqual(out["utterance"]["duration_ms"], 3000)
        # assembled exactly header + continuations, in order
        self.assertEqual(self.heard[0][0],
                         wav(b"a") + cont(b"b") + cont(b"c"))
        self.assertEqual(out["multimodal"]["audio_stream"]
                         ["utterances"], 1)
        self.assertEqual(out["multimodal"]["receipts"], 1)
        self.assertFalse(out["multimodal"]["session_live"])
        self.assertFalse(out["live"])
        blob = json.dumps(app.load_home())
        self.assertNotIn(base64.b64encode(wav(b"a")).decode()[:60],
                         blob)
        self.assertNotIn("data:audio", blob)

    def test_silence_coalesces_with_header_preroll(self):
        self.listen()
        out = self.send(1, wav(b"s"), NOW, level=0.0)
        self.assertTrue(out["coalesced"])
        out = self.send(2, cont(b"s"), NOW + 1, level=0.0)
        self.assertTrue(out["coalesced"])
        self.assertEqual(out["multimodal"]["audio_stream"]
                         ["coalesced_silence"], 2)
        self.assertEqual(self.heard, [])
        # speech continuation has no magic; header is retained
        out = self.send(3, cont(b"v"), NOW + 2, final=True)
        self.assertEqual(out["utterance"]["endpoint_reason"],
                         "final")
        assembled = self.heard[0][0]
        self.assertTrue(assembled.startswith(b"RIFF"))
        self.assertIn(cont(b"v"), assembled)
        self.assertIn("quokka-violet", out["reply"])

    def test_seq_magic_mime_and_rate_guards(self):
        self.listen()
        with self.assertRaisesRegex(ValueError, "container header"):
            self.send(1, cont(b"x"), NOW)
        with self.assertRaisesRegex(ValueError, "mime"):
            self.act("audio_chunk",
                     {"seq": 1, "level": 0.5, "duration_ms": 1000,
                      "audio": chunk(wav(), mime="audio/mpeg")},
                     now=NOW)
        self.send(1, wav(b"a"), NOW)
        dup = self.send(1, wav(b"a"), NOW + 1)
        self.assertTrue(dup["duplicate"])
        with self.assertRaisesRegex(ValueError, "conflict"):
            self.send(1, wav(b"z"), NOW + 1)
        self.send(2, cont(b"b"), NOW + 1)
        with self.assertRaisesRegex(ValueError, "out of order"):
            self.send(1, wav(b"a"), NOW + 1)
        dropped = self.send(3, cont(b"b"), NOW + 1.1)
        self.assertTrue(dropped["dropped"])
        self.assertEqual(dropped["reason"], "rate_limited")
        ok = self.send(4, cont(b"b"), NOW + 2, final=True)
        self.assertIn("reply", ok)

    def test_budget_duration_and_max_utterance(self):
        self.listen(max_chunks=2)
        self.send(1, wav(b"a"), NOW, level=0.0)
        self.send(2, cont(b"a"), NOW + 1, level=0.0)
        out = self.send(3, cont(b"a"), NOW + 2, level=0.0)
        self.assertTrue(out["audio_ended"])
        self.assertEqual(out["multimodal"]["audio_stream"]
                         ["state"], "ended_budget")
        self.listen(now=NOW + 3, max_seconds=5)
        out = self.send(4, wav(b"d"), NOW + 9)
        self.assertTrue(out["audio_ended"])
        self.assertEqual(out["multimodal"]["audio_stream"]
                         ["state"], "ended_duration")
        self.listen(now=NOW + 10, max_utterance_ms=2000)
        self.send(5, wav(b"e"), NOW + 10)
        out = self.send(6, cont(b"e"), NOW + 11)
        self.assertEqual(out["utterance"]["endpoint_reason"],
                         "max_duration")

    def test_no_speech_discarded_and_stream_continues(self):
        app.transcribe = lambda raw, mime: ""
        self.listen()
        out = self.send(1, wav(b"n"), NOW, final=True)
        self.assertTrue(out["no_speech"])
        self.assertNotIn("reply", out)
        self.assertEqual(out["multimodal"]["audio_stream"]
                         ["no_speech"], 1)
        self.assertEqual(out["multimodal"]["audio_stream"]
                         ["state"], "active")
        self.assertEqual(self.calls, [])
        app.transcribe = lambda raw, mime: "violet quokka again?"
        out = self.send(2, cont(b"n"), NOW + 1, final=True)
        self.assertIn("quokka-violet", out["reply"])

    def test_pause_clears_buffer_resume_needs_fresh_consent(self):
        self.listen()
        self.send(1, wav(b"p"), NOW)
        out = self.act("pause", now=NOW + 1)
        self.assertEqual(out["multimodal"]["audio_stream"]
                         ["state"], "paused")
        self.assertEqual(out["multimodal"]["audio_stream"]
                         ["buffered_bytes"], 0)
        self.act("resume", now=NOW + 2)
        with self.assertRaisesRegex(ValueError, "not active"):
            self.send(2, cont(b"p"), NOW + 3)
        self.listen(now=NOW + 4)
        out = self.send(2, wav(b"q"), NOW + 4, final=True)
        self.assertIn("reply", out)
        self.assertEqual(self.heard[-1][0], wav(b"q"))

    def test_barge_in_and_interrupt_discard(self):
        self.listen()
        out = self.send(1, wav(b"b"), NOW, level=0.9,
                        barge_in=True, echo_guard=True)
        self.assertTrue(out["speaking"])  # barge beats echo guard
        st = self.act("status", now=NOW)["multimodal"]
        self.assertEqual(st["audio_stream"]["barge_ins"], 1)
        self.assertEqual(st["generation"], 1)
        # echo-guarded chunk alone is silence, never pre-roll
        self.act("audio_stream_stop", now=NOW + 1)
        self.listen(now=NOW + 2)
        out = self.send(2, wav(b"t"), NOW + 2, level=0.9,
                        echo_guard=True)
        self.assertTrue(out["coalesced"])
        out = self.send(3, cont(b"v"), NOW + 3, final=True)
        # echo chunk is never pre-roll; only the container
        # header it carried is retained, exactly once (the
        # panel pauses the recorder while Devon speaks so
        # echo is not recorded in the first place)
        self.assertEqual(self.heard[-1][0].count(wav(b"t")), 1)
        self.assertTrue(self.heard[-1][0].endswith(cont(b"v")))
        # interrupt mid-analysis discards the utterance reply
        def interrupting(me, sess, q, raw, mime, transcript):
            app.multimodal_action(
                "interrupt", self.sid, "",
                {"session_id": self.mmid}, now=NOW + 5)
            return {"reply": "discard me"}
        app.register_multimodal_analyzer("local-test", interrupting)
        turns = self.act("status", now=NOW + 4)["multimodal"]["turns"]
        with self.assertRaisesRegex(ValueError, "interrupted"):
            self.send(4, cont(b"i"), NOW + 5, final=True)
        st = self.act("status", now=NOW + 5)["multimodal"]
        self.assertEqual(st["turns"], turns)

    def test_stop_and_forged_audio_earn_nothing(self):
        self.listen()
        self.send(1, wav(b"s"), NOW)
        out = self.act("audio_stream_stop", now=NOW + 1)
        self.assertEqual(out["multimodal"]["audio_stream"]
                         ["state"], "off")
        self.assertEqual(out["multimodal"]["audio_stream"]
                         ["buffered_bytes"], 0)
        with self.assertRaisesRegex(ValueError, "not active"):
            self.send(2, cont(b"s"), NOW + 2)
        home = app.load_home()
        scope = app.scope_of(self.sid, "")[0]
        me = app._me_of(home, scope)
        me["multimodal_session"]["audio_stream"]["utterances"] = 99
        me["multimodal_session"]["audio_stream"]["state"] = "active"
        app.save_home(home)
        st = self.act("status", now=NOW + 2)["multimodal"]
        self.assertEqual(st["state"], "forged_or_invalid")
        self.assertFalse(st["session_live"])
        self.assertIn("multimodal_session", app._EXPORT_DROP)
        self.assertIn("multimodal_session", app._IMPORT_NEVER)

    def test_utterance_barges_in_on_streamed_frame(self):
        out = app.multimodal_action(
            "start", "", "", {"sources": ["camera", "text"],
                              "consent": {"camera": True,
                                          "text": True}}, now=NOW)
        sid, mmid = out["session"], out["multimodal"]["id"]
        def act2(action, payload, now=NOW):
            p = dict(payload); p.setdefault("session_id", mmid)
            return app.multimodal_action(action, sid, "", p, now=now)
        act2("stream_start", {"consent": {"streaming": True},
                              "fps": 1.0})
        act2("stream_frame",
             {"seq": 1, "frame": {"source": "camera",
                                  "mime": "image/png",
                                  "data_b64": base64.b64encode(
                                      png()).decode()}})
        act2("audio_stream_start",
             {"consent": {"audio_streaming": True,
                          "microphone": True}})
        out = act2("audio_chunk",
                   {"seq": 1, "level": 0.6, "duration_ms": 1000,
                    "final": True, "audio": chunk(wav(b"f"))},
                   now=NOW + 2)
        self.assertTrue(out["streamed_frame"])
        self.assertEqual(out["stale_frame_seconds"], 2)
        self.assertGreater(self.calls[-1][1], 100)

    def test_surfaces_and_ui(self):
        self.listen()
        home = app.load_home()
        me = app._me_of(home, app.scope_of(self.sid, "")[0])
        reply, door = app.delegate_chat(me, "listening status",
                                        "listening status")
        self.assertEqual(door, "frontier.multimodal")
        self.assertIn("deployment live: false", reply)
        self.assertIn("raw audio is never kept", reply)
        reply, door = app.delegate_chat(me, "stop listening",
                                        "stop listening")
        self.assertIn("stopped", reply)
        vs = app.voice_status()
        self.assertFalse(vs["live"])
        self.assertIn("continuous_audio", vs["multimodal"])
        src = open(os.path.join(
            os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))), "app.py")).read()
        for needle in ('id="mmaudio"', '"audio_chunk"',
                       '"audio_stream_start"',
                       "consent:{audio_streaming:true",
                       "getUserMedia", "echoCancellation",
                       "mmRecorder.start(1000)"):
            self.assertIn(needle, src)

if __name__ == "__main__":
    unittest.main()
