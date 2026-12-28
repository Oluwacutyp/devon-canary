import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app

FAKE_KEY = "sk-test-" + "x" * 24 + "wxyz"

class Byok(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        self._gw = app.brain_gateway
        app.brain_gateway = lambda: ""
        self.s = app.auth_action("register", "byok_user", "password123", "")["session"]
        self.calls = []
        self._http = app._byok_http
        def fake(url, headers, payload):
            self.calls.append((url, dict(headers), payload))
            if "anthropic" in url:
                return 200, {"content": [{"type": "text", "text": "claude hi"}],
                             "usage": {"input_tokens": 10, "output_tokens": 5}}
            return 200, {"choices": [{"message": {"content": "byok hi"}}],
                         "usage": {"prompt_tokens": 11, "completion_tokens": 4}}
        app._byok_http = fake
    def tearDown(self):
        app._byok_http = self._http
        app.brain_gateway = self._gw

    def test_vault_masked_state_export_isolation_guest_refused(self):
        with self.assertRaises(ValueError):
            app.byok_action("add", "", provider="openai", api_key=FAKE_KEY)
        st = app.byok_action("add", self.s, provider="openai", api_key=FAKE_KEY,
                             model="gpt-4o-mini")
        rows = st["byok"]["providers"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["provider"], "openai")
        self.assertTrue(rows[0]["masked"].endswith("wxyz"))
        blob = json.dumps(st)
        self.assertNotIn(FAKE_KEY, blob)
        self.assertNotIn("key_enc", blob)
        exp = json.dumps(app.export_data(self.s))
        self.assertNotIn(FAKE_KEY, exp)
        self.assertNotIn("key_enc", exp)
        home = app.load_home()
        raw = json.dumps(home)
        self.assertNotIn(FAKE_KEY, raw)  # encrypted at rest
        s2 = app.auth_action("register", "byok_two", "password123", "")["session"]
        self.assertEqual(app.personal_state(s2)["byok"]["providers"], [])
        with self.assertRaises(ValueError):
            app.byok_action("revoke", s2, provider="openai")

    def test_ladder_user_key_first_usage_cost_then_system(self):
        app.byok_action("add", self.s, provider="openrouter", api_key=FAKE_KEY)
        home = app.load_home()
        me = next(iter(home["scopes"].values()))
        reply = app.groq_chat(me, "hello")
        self.assertEqual(reply, "byok hi")
        url, headers, payload = self.calls[-1]
        self.assertIn("openrouter.ai", url)
        self.assertEqual(headers.get("Authorization"), "Bearer " + FAKE_KEY)
        row = app.personal_state(self.s)["byok"]["providers"][0]
        # usage recorded on the me copy the caller saves; persist like chat does
        home["scopes"][next(iter(home["scopes"]))] = me
        app.save_home(home)
        row = app.personal_state(self.s)["byok"]["providers"][0]
        self.assertEqual(row["usage"]["calls"], 1)
        self.assertEqual(row["usage"]["prompt_tokens"], 11)
        self.assertIn("est_cost_usd", row["usage"])

    def test_test_connection_anthropic_shape_and_rotate_revoke(self):
        app.byok_action("add", self.s, provider="anthropic", api_key=FAKE_KEY)
        out = app.byok_action("test", self.s, provider="anthropic")
        self.assertTrue(out["ok"])
        url, headers, payload = self.calls[-1]
        self.assertIn("anthropic.com", url)
        self.assertEqual(headers.get("x-api-key"), FAKE_KEY)
        self.assertIn("anthropic-version", headers)
        new_key = "sk-ant-" + "y" * 24 + "abcd"
        st = app.byok_action("rotate", self.s, provider="anthropic", api_key=new_key)
        self.assertTrue(st["byok"]["providers"][0]["masked"].endswith("abcd"))
        self.assertNotIn(new_key, json.dumps(st))
        st = app.byok_action("revoke", self.s, provider="anthropic")
        self.assertEqual(st["byok"]["providers"], [])

    def test_custom_endpoint_validation_and_primary_order(self):
        with self.assertRaises(ValueError):
            app.byok_action("add", self.s, provider="custom", api_key=FAKE_KEY,
                            base_url="http://insecure.example/v1", model="m")
        with self.assertRaises(ValueError):
            app.byok_action("add", self.s, provider="nope", api_key=FAKE_KEY)
        app.byok_action("add", self.s, provider="groq", api_key=FAKE_KEY)
        st = app.byok_action("add", self.s, provider="custom", api_key=FAKE_KEY,
                             base_url="https://llm.example.com/v1", model="my-model")
        self.assertEqual([r["provider"] for r in st["byok"]["providers"]],
                         ["groq", "custom"])
        st = app.byok_action("primary", self.s, provider="custom")
        self.assertEqual(st["byok"]["providers"][0]["provider"], "custom")
        self.assertTrue(st["byok"]["providers"][0]["primary"])

    def test_failed_user_key_falls_to_next_then_named(self):
        app.byok_action("add", self.s, provider="openai", api_key=FAKE_KEY)
        app.byok_action("add", self.s, provider="gemini", api_key=FAKE_KEY)
        def flaky(url, headers, payload):
            self.calls.append((url, dict(headers), payload))
            if "openai.com" in url:
                return 401, {"error": {"message": "bad key"}}
            return 200, {"choices": [{"message": {"content": "gemini hi"}}],
                         "usage": {"prompt_tokens": 3, "completion_tokens": 2}}
        app._byok_http = flaky
        home = app.load_home(); me = next(iter(home["scopes"].values()))
        self.assertEqual(app.groq_chat(me, "hi"), "gemini hi")
        self.assertEqual(len(self.calls), 2)

    def test_ui_and_health_markers(self):
        html = app.HTML
        self.assertIn("byok", html.lower())
        self.assertIn("/api/byok", html)
        self.assertIn("Your API keys", html)

if __name__ == "__main__":
    unittest.main()
