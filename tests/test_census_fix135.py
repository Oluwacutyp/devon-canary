import hashlib, os, sys, tempfile, time, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), "src"))
sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), "src", "tests"))
import app
import conftest


def record(me, prov="gemini", **kw):
    args = dict(provider=prov,
                model="gemini-2.5-flash" if prov == "gemini"
                else "openai/gpt-oss-120b",
                chain_attempted=["gemini"] if prov == "gemini"
                else ["gemini", "groq"],
                latency_ms=120,
                usage={"prompt_tokens": 10,
                       "completion_tokens": 5},
                request_id_hash=hashlib.sha256(
                    prov.encode()).hexdigest(),
                cap_enforced=True, timeout_ms=10000)
    args.update(kw)
    return app.record_brain_provider_receipt(me, **args)


class Fix135(unittest.TestCase):
    def setUp(self):
        self.mock = app.MOCK
        app.MOCK = False
        self.addCleanup(setattr, app, "MOCK", self.mock)
        self.me = app._sanitize_me(app._blank(),
                                   "guest:brain-test")

    def test_brain_signed_receipts_validated(self):
        for kw in ({"chain_attempted": ["groq"]},
                   {"model": "gpt-4o"},
                   {"cap_enforced": False},
                   {"latency_ms": 99999},
                   {"usage": {"prompt_tokens": -1,
                              "completion_tokens": 0}},
                   {"request_id_hash": "nope"},
                   {"fresh_at": int(time.time()) + 600},
                   {"fresh_at": int(time.time()) - 7200}):
            with self.assertRaises(ValueError, msg=str(kw)):
                record(self.me, "gemini", **kw)
        self.assertEqual(self.me["receipts"], [])
        with self.assertRaises(ValueError):
            record(app._blank(), "gemini")
        app.MOCK = True
        with self.assertRaises(ValueError):
            record(self.me, "groq")
        app.MOCK = False
        record(self.me, "gemini")
        self.assertTrue(app._brain_surface(self.me)["live"])
        self.assertFalse(app._brain_surface(self.me)
                         ["measurement"]["fallback_proven"])
        record(self.me, "groq")
        bs = app._brain_surface(self.me)
        self.assertEqual(bs["measurement"]["legs_present"],
                         ["gemini", "groq"])
        self.assertTrue(bs["measurement"]["fallback_proven"])

    def test_brain_forged_cross_scope_laundered(self):
        import copy, json
        record(self.me, "gemini"); record(self.me, "groq")
        forged = json.loads(json.dumps(self.me))
        forged["receipts"][-1]["brain"]["latency_ms"] = 1
        self.assertFalse(app._brain_surface(forged)["live"])
        other = app._sanitize_me(app._blank(), "guest:other")
        other["receipts"] = self.me["receipts"]
        self.assertFalse(app._brain_surface(other)["live"])
        for mutate in (
                lambda m: m.update(
                    receipts=list(reversed(m["receipts"])) * 3,
                    receipt_seq=0),
                lambda m: app._authorize_prune(m, [1, 2])):
            m2 = copy.deepcopy(self.me); mutate(m2)
            self.assertFalse(app._brain_surface(m2)["live"])

    def test_a11y_shell_landmarks_labels(self):
        h = app.HTML
        for needle in ('class="skip" href="#q"',
                       '<main class="layout"', 'role="log"',
                       'aria-label="Conversation with Devon"',
                       'for="q"', 'for="k"', 'for="jcontent"',
                       'for="jmode"',
                       'aria-labelledby="h-judge"',
                       'role="status"', 'aria-hidden="true"',
                       ":focus-visible",
                       "prefers-reduced-motion",
                       "min-height:44px",
                       "@media(max-width:640px)", "38dvh",
                       "position:sticky", 'name="theme-color"',
                       'name="description"', 'id="script"',
                       "esc(b.say)", "plan, not proof",
                       "Getting set up", "renderChips",
                       "AbortController", "aria-live",
                       "New home", "Born tools",
                       "birth a tool that flags stale repos"):
            self.assertIn(needle, h)

    def test_registry_17_after_brain_a11y(self):
        self.assertEqual(len(conftest.RESIDUALS), 4)
        ids = [i for v in conftest.RESIDUALS.values()
               for i in v]
        self.assertEqual(len(ids), 17)
        self.assertEqual(set(conftest.RESIDUALS),
                         set(conftest.REASONS))
        self.assertNotIn("test_demo_evidence_a11y.py",
                         conftest.RESIDUALS)
        self.assertEqual(
            len(conftest.RESIDUALS["test_brain_fallback.py"]),
            2)


if __name__ == "__main__":
    unittest.main()
