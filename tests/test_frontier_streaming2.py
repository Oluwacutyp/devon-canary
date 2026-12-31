import json, os, unittest
os.environ.setdefault("DEVON_MOCK", "1")
import app

def sse(*objs):
    out = []
    for o in objs:
        out.append("data: " + (o if isinstance(o, str)
                               else json.dumps(o)))
        out.append("")
    return out

class T(unittest.TestCase):
    def setUp(self):
        app._trace_begin()
        self.got = []
        app._trace_local.progress = self.got.append
        self._mock = app.MOCK
        app.MOCK = False
    def tearDown(self):
        app._trace_local.progress = None
        app.MOCK = self._mock
    def tokens(self):
        return "".join(e["text"] for e in self.got
                       if e.get("kind") == "token")

    def test_openai_parser_drops_reasoning(self):
        rows = list(app._sse_tokens(sse(
            {"choices": [{"delta": {"reasoning_content": "secret plan",
                                    "content": "Hel"}}]},
            {"choices": [{"delta": {"content": "lo"}}]},
            {"choices": [], "usage": {"total_tokens": 9}},
            "[DONE]"), "openai"))
        self.assertEqual("".join(r[0] for r in rows), "Hello")
        self.assertEqual(rows[-1][1]["total_tokens"], 9)
        self.assertNotIn("secret plan", str(rows))

    def test_anthropic_and_gemini_parsers(self):
        rows = list(app._sse_tokens(sse(
            {"type": "message_start",
             "message": {"usage": {"input_tokens": 5}}},
            {"type": "content_block_delta",
             "delta": {"type": "thinking_delta", "thinking": "x"}},
            {"type": "content_block_delta",
             "delta": {"type": "text_delta", "text": "Hi "}},
            {"type": "message_delta",
             "usage": {"output_tokens": 3}}), "anthropic"))
        self.assertEqual("".join(r[0] for r in rows), "Hi ")
        usage = {}
        for _, u in rows:
            if u: usage.update(u)
        self.assertEqual(usage, {"input_tokens": 5,
                                 "output_tokens": 3})
        rows = list(app._sse_tokens(sse(
            {"candidates": [{"content": {"parts": [
                {"text": "thought", "thought": True},
                {"text": "Yo"}]}}],
             "usageMetadata": {"totalTokenCount": 4}}), "gemini"))
        self.assertEqual(rows[0][0], "Yo")

    def test_gate_holds_then_releases_and_flushes(self):
        g = app._TokenGate("groq", "m")
        self.assertEqual(g.feed("short"), "")
        self.assertEqual(self.tokens(), "")
        g.feed(" reply\nmore")
        self.assertEqual(self.tokens(), "short reply\nmore")
        g2 = app._TokenGate("groq", "m")
        g2.feed("tiny")
        g2.flush()
        self.assertIn("tiny", self.tokens())

    def test_gate_suppresses_secret_think_json(self):
        for bad in ("<think>plan</think>answer",
                    '{"error": "x", "choices": []}',
                    "key is gsk_" + "A" * 24 + " ok"):
            self.got.clear()
            g = app._TokenGate("groq", "m")
            g.feed(bad + "\n")
            g.flush()
            self.assertTrue(g.suppressed, bad)
            self.assertEqual(self.tokens(), "", bad)

    def test_stream_post_emits_and_http_error_resets(self):
        lines = [l.encode() for l in sse(
            {"choices": [{"delta": {"content":
                "A long enough first chunk of reply text here\n"}}]},
            {"choices": [{"delta": {"content": "second"}}]},
            "[DONE]")]
        class R:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def __iter__(self): return iter(lines)
        st, txt, usg, err = app._stream_post(
            "https://example.invalid/v1", {}, {"model": "m"},
            opener=lambda req, timeout=0: R())
        self.assertEqual((st, txt), (200,
            "A long enough first chunk of reply text here\nsecond"))
        self.assertEqual(self.tokens(), txt)
        # error after tokens -> reset frame, status preserved
        import io, urllib.error
        def boom(req, timeout=0):
            raise urllib.error.HTTPError(
                req.full_url, 429, "rl", {},
                io.BytesIO(b'{"error":{"message":"per minute"}}'))
        st, txt, usg, err = app._stream_post(
            "https://example.invalid/v1", {}, {"model": "m"},
            opener=boom)
        self.assertEqual(st, 429)
        self.assertEqual(err["error"]["message"], "per minute")

    def test_chat_stream_token_frames_and_ttft(self):
        orig = app.chat
        def fake(*a, **k):
            k["progress"]({"kind": "token", "text": "Hel"})
            k["progress"]({"kind": "token", "text": "lo"})
            return {"reply": "Hello", "tool": "groq.brain"}
        app.chat = fake
        try:
            frames = list(app.chat_stream("hi", heartbeat_s=5))
        finally:
            app.chat = orig
        kinds = [e for e, _ in frames]
        self.assertEqual(kinds, ["token", "token", "result"])
        m = frames[-1][1]["streaming_metrics"]
        self.assertEqual((m["frames"], m["chars"]), (2, 5))
        self.assertIsNotNone(m["first_token_ms"])
        seqs = [o["seq"] for _, o in frames]
        self.assertEqual(seqs, sorted(seqs))

    def test_groq_ladder_streams_only_when_opted_in(self):
        calls = []
        orig = {k: getattr(app, k) for k in
                ("brain_gateway", "_byok_chat", "_groq_models",
                 "_stream_post", "_groq_post", "record_brain_receipt",
                 "memory_context", "active_identity", "_local_now")}
        import datetime
        app.brain_gateway = lambda: "https://gw.invalid"
        app._byok_chat = lambda *a, **k: None
        app._groq_models = lambda: ["model-a"]
        app.record_brain_receipt = lambda *a, **k: None
        app.memory_context = lambda me: {"facts": []}
        app.active_identity = lambda me: {}
        app._local_now = lambda me: (datetime.datetime(2026, 12, 31),
                                     "MST")
        def fake_stream(url, headers, payload, style, prov, model,
                        timeout=90):
            calls.append(payload)
            app._token_event("Streamed reply text\n", prov, model)
            return 200, "Streamed reply text", {"total_tokens": 7}, {}
        app._stream_post = fake_stream
        app._groq_post = lambda gw, p: (_ for _ in ()).throw(
            AssertionError("plain post used while streaming"))
        try:
            me = {"tasks": [], "chat": [], "settings": {}}
            out = app.groq_chat(me, "hi", stream_tokens=True)
            self.assertEqual(out, "Streamed reply text")
            self.assertEqual(self.tokens(), "Streamed reply text\n")
            self.assertTrue(calls[0]["stream_options"]
                            ["include_usage"])
            # default (planner/isolated shape): no streaming
            app._groq_post = lambda gw, p: {
                "choices": [{"message": {"content": "plain"}}],
                "usage": {}}
            self.got.clear(); calls.clear()
            self.assertEqual(app.groq_chat(me, "hi"), "plain")
            self.assertEqual(calls, [])
            self.assertEqual(self.tokens(), "")
        finally:
            for k, v in orig.items():
                setattr(app, k, v)

    def test_byok_anthropic_streaming_usage(self):
        me = {"byok": {"anthropic": {
            "key_enc": app._tg_encrypt("sk-ant-testkey123"),
            "model": "claude-x", "base_url": "", "enabled": True,
            "usage": {}}}, "byok_order": ["anthropic"]}
        orig = app._stream_post
        def fake(url, headers, payload, style, prov, model,
                 timeout=90):
            self.assertEqual(style, "anthropic")
            self.assertIn("x-api-key", headers)
            app._token_event("Byok streamed\n", prov, model)
            return 200, "Byok streamed", {
                "input_tokens": 10, "output_tokens": 4}, {}
        app._stream_post = fake
        try:
            out = app._byok_chat(
                me, [{"role": "user", "content": "hi"}], 100,
                stream_tokens=True)
        finally:
            app._stream_post = orig
        self.assertEqual(out, "Byok streamed")
        u = me["byok"]["anthropic"]["usage"]
        self.assertEqual((u["prompt_tokens"],
                          u["completion_tokens"]), (10, 4))
        self.assertEqual(self.tokens(), "Byok streamed\n")

    def test_status_and_client_wiring(self):
        st = app.progress_status()
        self.assertEqual(st["version"], "streaming-tokens-v2")
        self.assertTrue(st["token_deltas"])
        self.assertTrue(st["final_result_authoritative"])
        src = open(app.__file__).read()
        self.assertIn('ev==="token"', src)
        self.assertIn('ev.kind==="token_reset"', src)
        self.assertIn("stream_tokens=True", src)
        # exactly one opt-in call site (main brain), rest default off
        self.assertEqual(src.count("stream_tokens=True"), 1)

if __name__ == "__main__":
    unittest.main()
