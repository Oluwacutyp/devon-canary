"""frontier-multimodal1: live show/ask/refine, generic mechanism.

Voice/image/transcribe organs existed separately; there was no
camera/screen session with consent, retention, sequencing,
interrupt or proof. Unseen values throughout; local analyzer
evidence must never earn session/deployment live."""
import base64, json, os, struct, sys, tempfile, unittest, zlib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = 1_800_000_000.0

def png(w=64, h=48, rgb=(20, 120, 200)):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))

def frame(raw=None, source="camera", mime="image/png"):
    return {"source": source, "mime": mime,
            "data_b64": base64.b64encode(raw or png()).decode()}

class FrontierMultimodal1(unittest.TestCase):
    def setUp(self):
        app._MM_ANALYZERS[:] = []
        self.calls = []
        def analyze(me, sess, question, raw, mime, transcript):
            self.calls.append((question, len(raw or b""), mime,
                               transcript))
            return {"reply": "I see a quokka-blue rectangle. " +
                    question, "model": "local-test"}
        app.register_multimodal_analyzer("local-test", analyze)
        out = app.multimodal_action(
            "start", "", "", {"sources": ["camera", "text"],
                              "consent": {"camera": True,
                                          "text": True}}, now=NOW)
        self.sid = out["session"]
        self.mmid = out["multimodal"]["id"]
        self.assertTrue(self.sid)
        self.assertFalse(out["live"])
        self.assertFalse(out["multimodal"]["session_live"])

    def tearDown(self):
        app._MM_ANALYZERS[:] = []

    def act(self, action, payload=None, now=NOW, sid=None):
        p = dict(payload or {})
        p.setdefault("session_id", self.mmid)
        return app.multimodal_action(action, sid or self.sid, "",
                                     p, now=now)

    def test_consent_sources_retention_required(self):
        for payload in (
                {"sources": ["screen"], "consent": {}},
                {"sources": ["screen"],
                 "consent": {"screen": "yes"}},
                {"sources": ["telepathy"],
                 "consent": {"telepathy": True}},
                {"sources": ["image"], "consent": {"image": True},
                 "retention": "forever"}):
            with self.assertRaises(ValueError):
                app.multimodal_action("start", "", "", payload,
                                      now=NOW)

    def test_frame_magic_mime_dimensions_and_sequence(self):
        out = self.act("observe", {"seq": 2, "frame": frame()})
        self.assertEqual(out["frame"]["width"], 64)
        self.assertEqual(out["frame"]["height"], 48)
        dup = self.act("observe", {"seq": 2, "frame": frame()})
        self.assertTrue(dup["duplicate"])
        with self.assertRaisesRegex(ValueError, "conflict"):
            self.act("observe", {"seq": 2,
                                 "frame": frame(png(rgb=(1, 2, 3)))})
        with self.assertRaisesRegex(ValueError, "out of order"):
            self.act("observe", {"seq": 1, "frame": frame()})
        for bad in (frame(b"not an image at all" * 20),
                    frame(mime="image/jpeg"),
                    frame(png(8, 8)),
                    frame(source="screen")):
            with self.assertRaises(ValueError):
                self.act("observe", {"seq": 3, "frame": bad})

    def test_ask_refine_receipt_ephemeral_and_stale_named(self):
        with self.assertRaisesRegex(ValueError, "frame_required"):
            self.act("ask", {"question": "what is this?"})
        out = self.act("ask", {"seq": 1, "question": "what colour?",
                               "frame": frame()}, now=NOW)
        self.assertIn("quokka-blue", out["reply"])
        self.assertEqual(out["receipt"]["evidence_kind"], "local")
        self.assertFalse(out["multimodal"]["session_live"])
        self.assertFalse(out["live"])
        self.assertFalse(out["saved_frame"])
        # raw frame bytes / data URI are nowhere in persisted home
        home = app.load_home()
        blob = json.dumps(home)
        self.assertNotIn(base64.b64encode(png()).decode()[:80], blob)
        self.assertNotIn("data:image/png;base64", blob)
        # refine without a new frame names staleness, uses history
        out2 = self.act("ask", {"question": "and its shape?"},
                        now=NOW + 45)
        self.assertEqual(out2["stale_frame_seconds"], 45)
        self.assertEqual(out2["multimodal"]["receipts"], 2)
        me = app._me_of(app.load_home(),
                        app.scope_of(self.sid, "")[0])
        sess = app._mm_clean(me, app._mm_scope_hash(
            app.scope_of(self.sid, "")[0]), now=NOW + 45)
        self.assertIsNotNone(sess)
        self.assertEqual(sess["receipts"][1]["prev"],
                         sess["receipts"][0]["hash"])

    def test_save_frame_opt_in_only(self):
        out = self.act("ask", {"seq": 1, "question": "keep this",
                               "frame": frame(),
                               "save_frame": True})
        self.assertTrue(out["saved_frame"])
        me = app._me_of(app.load_home(), app.scope_of(self.sid, "")[0])
        media = me.get("media") or []
        self.assertTrue(any(
            str(r.get("data_uri", "")).startswith(
                "data:image/png;base64") for r in media))

    def test_pause_resume_interrupt_discards_and_stop(self):
        self.act("pause")
        with self.assertRaisesRegex(ValueError, "paused"):
            self.act("ask", {"seq": 1, "question": "x",
                             "frame": frame()})
        self.act("resume")
        # interrupt landing mid-analysis discards the reply
        def interrupting(me, sess, q, raw, mime, transcript):
            app.multimodal_action(
                "interrupt", self.sid, "",
                {"session_id": self.mmid}, now=NOW)
            return {"reply": "should be discarded"}
        app.register_multimodal_analyzer("local-test", interrupting)
        with self.assertRaisesRegex(ValueError, "interrupted"):
            self.act("ask", {"seq": 1, "question": "x",
                             "frame": frame()})
        st = self.act("status")["multimodal"]
        self.assertEqual(st["turns"], 0)
        self.assertEqual(st["generation"], 1)
        self.act("stop")
        with self.assertRaisesRegex(ValueError, "ended"):
            self.act("ask", {"seq": 2, "question": "x",
                             "frame": frame()})

    def test_forged_and_cross_scope_session_earns_nothing(self):
        self.act("ask", {"seq": 1, "question": "x",
                         "frame": frame()})
        home = app.load_home()
        scope = app.scope_of(self.sid, "")[0]
        me = app._me_of(home, scope)
        me["multimodal_session"]["state"] = "active"
        me["multimodal_session"]["receipts"][0][
            "evidence_kind"] = "provider"
        me["multimodal_session"]["receipts"][0][
            "proof_ref"] = "provider:forged"
        app.save_home(home)
        st = self.act("status")["multimodal"]
        self.assertEqual(st["state"], "forged_or_invalid")
        self.assertFalse(st["session_live"])
        # a different guest scope cannot see/use the session
        other = app.multimodal_action("status", "", "", {},
                                      now=NOW)
        self.assertEqual(other["multimodal"]["state"], "none")
        self.assertIn("multimodal_session", app._EXPORT_DROP)
        self.assertIn("multimodal_session", app._IMPORT_NEVER)

    def test_audio_magic_and_transcript_ask(self):
        app._MM_ANALYZERS[:] = []
        app.register_multimodal_analyzer(
            "local-test",
            lambda me, s, q, raw, mime, tr: {
                "reply": "heard: " + tr})
        orig = app.transcribe
        app.transcribe = lambda raw, mime: "what is the quokka?"
        try:
            out = app.multimodal_action(
                "start", "", "",
                {"sources": ["microphone", "text"],
                 "consent": {"microphone": True, "text": True}},
                now=NOW)
            sid, mmid = out["session"], out["multimodal"]["id"]
            wav = b"RIFF" + struct.pack("<I", 200) + b"WAVE" + \
                b"\x00" * 200
            out = app.multimodal_action(
                "ask", sid, "",
                {"session_id": mmid, "seq": 1,
                 "audio": {"source": "microphone",
                           "mime": "audio/wav",
                           "data_b64": base64.b64encode(
                               wav).decode()}}, now=NOW)
            self.assertIn("quokka", out["reply"])
            with self.assertRaisesRegex(ValueError, "mime"):
                app.multimodal_action(
                    "ask", sid, "",
                    {"session_id": mmid, "seq": 2,
                     "question": "x",
                     "audio": {"source": "microphone",
                               "mime": "audio/mpeg",
                               "data_b64": base64.b64encode(
                                   wav).decode()}}, now=NOW)
        finally:
            app.transcribe = orig

    def test_provider_ladder_image_parts_and_unavailable_named(self):
        app._MM_ANALYZERS[:] = []
        me = {"byok": {"gemini": {
                    "enabled": True, "key_enc": "x",
                    "model": "gemini-test"}},
              "byok_order": ["gemini"]}
        seen = {}
        orig_call = app._byok_call
        def fake_call(me_, prov, messages, max_tokens):
            seen["prov"] = prov
            seen["content"] = messages[0]["content"]
            return "provider sees it"
        app._byok_call = fake_call
        try:
            out = app._mm_provider_analyze(
                me, "what?", png(), "image/png", "", [])
        finally:
            app._byok_call = orig_call
        self.assertEqual(out["evidence_kind"], "provider")
        self.assertEqual(seen["prov"], "gemini")
        self.assertTrue(any(
            p.get("type") == "image_url" and
            p["image_url"]["url"].startswith(
                "data:image/png;base64,")
            for p in seen["content"]))
        # no analyzer + no key = named unavailable, never fake
        env = {k: os.environ.pop(k, None)
               for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY")}
        try:
            with self.assertRaisesRegex(
                    RuntimeError, "analyzer unavailable"):
                app._mm_provider_analyze(
                    {"byok": {}, "byok_order": []},
                    "what?", png(), "image/png", "", [])
        finally:
            for k, v in env.items():
                if v is not None:
                    os.environ[k] = v

    def test_external_analyzer_needs_proof_and_status_surfaces(self):
        app.register_multimodal_analyzer(
            "ext-test", lambda *a: {"reply": "hi"}, external=True)
        with self.assertRaisesRegex(RuntimeError, "proof missing"):
            self.act("ask", {"seq": 1, "question": "x",
                             "frame": frame()})
        vs = app.voice_status()
        self.assertFalse(vs["live"])
        self.assertEqual(vs["multimodal"]["retention_default"],
                         "ephemeral")
        reply, door = app.delegate_chat({}, "multimodal status",
                                        "multimodal status")
        self.assertEqual(door, "frontier.multimodal")
        self.assertIn("deployment live: false", reply)

    def test_ui_and_route_present(self):
        src = open(os.path.join(
            os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))), "app.py")).read()
        for needle in ('id="mmbtn"', 'id="mmpanel"',
                       "getDisplayMedia", "getUserMedia({video:true",
                       '"/api/multimodal"',
                       "multimodal_action(d.get"):
            self.assertIn(needle, src)

if __name__ == "__main__":
    unittest.main()
