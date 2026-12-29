import io, json, os, sys, tempfile, unittest, urllib.error
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix5.json"))
import app

class DoorsGroqFix5(unittest.TestCase):
    def test_money_phrases_not_health(self):
        self.assertEqual(app.classify_door("save money for the gym"), "money")
        self.assertEqual(app.classify_door("study my budget"), "money")
        self.assertEqual(app.classify_door("health plan to save money"), "health")
        self.assertEqual(app.classify_door("budget for healthier food"), "money")
    def test_rate_limit_hours_without_seconds(self):
        for body, want in [(b"try again in 1h2m", 3720), (b"try again in 1h", 3600),
                           (b"tokens per day try again in 2h", 7200)]:
            e = urllib.error.HTTPError("x", 429, "", {}, io.BytesIO(body))
            self.assertEqual(app._rate_limit_info(e)[1], want, body)
    def test_401_invalidates_brain_gateway(self):
        app._brain_gw["url"] = "https://gw.invalid"; app._connector_reset()
        def bad(): raise urllib.error.HTTPError("x", 401, "", {}, io.BytesIO(b""))
        with self.assertRaises(urllib.error.HTTPError):
            app._connector_call("groq", bad, retries=0)
        self.assertIsNone(app._brain_gw["url"])
    def test_429_shrinks_same_model(self):
        seen = []
        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def read(self): return json.dumps({"choices":[{"message":{"content":"ok"}}]}).encode()
        def fake(req, timeout=0):
            seen.append(json.loads(req.data.decode())["max_tokens"])
            if len(seen) == 1:
                raise urllib.error.HTTPError(req.full_url, 429, "", {}, None)
            return Resp()
        orig = (app.brain_gateway, app._byok_chat, app.urllib.request.urlopen, app._time.sleep)
        app.brain_gateway = lambda: "https://gw.invalid"; app._byok_chat = lambda *a, **k: None
        app.urllib.request.urlopen = fake; app._time.sleep = lambda s: None
        try: out = app.groq_chat(app._blank(), "research prompt", max_tokens=4200)
        finally: (app.brain_gateway, app._byok_chat, app.urllib.request.urlopen, app._time.sleep) = orig
        self.assertEqual((out, seen), ("ok", [4200, 2100]))
if __name__ == "__main__": unittest.main()
