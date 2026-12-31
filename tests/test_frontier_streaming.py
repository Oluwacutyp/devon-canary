"""frontier-streaming1: streaming progress / perceived latency.

Broken before: /api/chat was request/response only. The wait row
showed "Working… (Ns)" with no real step until the whole reply
landed, even though a real trace of tool/model/fetch steps existed
server-side and only rendered afterwards under Thinking.

Fixed: stream:true returns SSE — request accepted first, then real
model/tool/fetch steps as they start/finish, measured heartbeats,
one final result frame identical to the JSON payload. No invented
stages, no fake percent."""
import json, os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app


class ProgressCore(unittest.TestCase):
    def test_trace_step_streams_redacted(self):
        events = []
        app._trace_begin()
        app._trace_local.progress = events.append
        try:
            app._trace_event("tool", "demo.tool",
                             "token=supersecretvalue123", ms=12)
        finally:
            app._trace_local.progress = None
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["name"], "demo.tool")
        self.assertEqual(events[0]["status"], "ok")
        self.assertEqual(events[0]["ms"], 12)
        self.assertNotIn("supersecretvalue123", events[0]["detail"])
        self.assertNotIn("percent", events[0])

    def test_dead_sink_never_breaks_reply_path(self):
        app._trace_begin()
        app._trace_local.progress = lambda ev: 1 / 0
        try:
            app._progress_event("model", "groq x", "started")
            app._trace_event("tool", "demo.tool", "done", ms=1)
        finally:
            app._trace_local.progress = None
        self.assertEqual(len(app._trace_events()), 1)

    def test_status_honesty_and_sse_frame(self):
        st = app.progress_status()
        self.assertTrue(st["real_steps_only"])
        self.assertFalse(st["fake_percent"])
        frame = app._sse_frame("progress", {"name": "x"}).decode()
        self.assertTrue(frame.startswith("event: progress\ndata: "))
        self.assertTrue(frame.endswith("\n\n"))
        self.assertEqual(json.loads(frame.split("data: ", 1)[1]),
                         {"name": "x"})


class ChatStream(unittest.TestCase):
    def test_greeting_first_event_accepted_then_result(self):
        frames = list(app.chat_stream("hello", session=""))
        self.assertEqual(frames[0][0], "progress")
        self.assertEqual(frames[0][1]["name"], "request accepted")
        self.assertEqual(frames[-1][0], "result")
        self.assertTrue(frames[-1][1]["reply"])
        seqs = [obj["seq"] for _ev, obj in frames]
        self.assertEqual(seqs, sorted(seqs))
        self.assertEqual(len(set(seqs)), len(seqs))

    def test_slow_job_first_event_before_result_and_heartbeat(self):
        orig = app._chat_locked
        def slow(msg, low, scope, is_owner, idem="", owner_key="",
                 chat_id="", tz=""):
            time.sleep(0.25)
            app._trace_event("tool", "slow.tool", "finished", ms=250)
            return {"reply": "done", "tool": "slow"}
        app._chat_locked = slow
        try:
            t0 = time.time()
            frames = []
            first_at = None
            for ev, obj in app.chat_stream(
                    "do the slow thing", session="",
                    heartbeat_s=0.05):
                if first_at is None:
                    first_at = time.time() - t0
                frames.append((ev, obj))
            total = time.time() - t0
        finally:
            app._chat_locked = orig
        # Perceived latency: first real event lands well before the
        # 0.25s job finishes; heartbeats are measured elapsed only.
        self.assertLess(first_at, 0.15)
        self.assertGreaterEqual(total, 0.25)
        kinds = [ev for ev, _obj in frames]
        self.assertIn("heartbeat", kinds)
        names = [obj.get("name") for ev, obj in frames
                 if ev == "progress"]
        self.assertEqual(names[0], "request accepted")
        self.assertIn("slow.tool", names)
        self.assertEqual(frames[-1][1]["reply"], "done")

    def test_plain_chat_unchanged_without_progress(self):
        r = app.chat("hello", session="")
        self.assertTrue(r["reply"])

    def test_model_start_streams_before_completion(self):
        events = []
        orig_gw, orig_byok, orig_post = (
            app.brain_gateway, app._byok_chat, app._groq_post)
        app.brain_gateway = lambda: "http://gateway.invalid"
        app._byok_chat = lambda me, messages, max_tokens: None
        app._groq_post = lambda gw, payload: {
            "choices": [{"message": {"content": "hi there"}}],
            "usage": {}}
        me = {"identity": {}, "tasks": [], "chat": [],
              "settings": {}, "facts": []}
        app._trace_begin()
        app._trace_local.progress = events.append
        try:
            out = app.groq_chat(me, "say hi")
        finally:
            app._trace_local.progress = None
            app.brain_gateway, app._byok_chat, app._groq_post = (
                orig_gw, orig_byok, orig_post)
        self.assertIn("hi there", out)
        running = [e for e in events if e["status"] == "running"]
        self.assertTrue(any(e["name"].startswith("groq ")
                            for e in running), events)


class Wiring(unittest.TestCase):
    def test_server_and_client_wired(self):
        src = open(os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "app.py")).read()
        self.assertIn('d.get("stream") is True', src)
        self.assertIn("text/event-stream", src)
        self.assertIn("fetchChatStream", src)
        self.assertIn("stream:true", src)
        self.assertIn("ev=>wait.progress(ev)", src)
        self.assertIn('"streaming": progress_status()', src)
        # JSON fallback preserved when the response is not SSE.
        self.assertIn('!ct.includes("text/event-stream")', src)


if __name__ == "__main__":
    unittest.main()
