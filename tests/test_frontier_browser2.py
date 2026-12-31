"""frontier-browser2: real CDP runner wiring, proof-gated."""
import base64, json, os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
DAY = datetime(2026, 12, 31, 9, 0)
PNG = base64.b64encode(b"\x89PNG-fake-pixel-bytes").decode()
def me(auth="execute", sid="scope-a"):
    return {"settings": {"proactive": True, "authority": auth},
            "tasks": [], "reminders": [], "delegate_ledger": [],
            "artifacts": [], "identity": {"name": "A"}, "facts": [],
            "scope_id": sid}
class FakeEngine:
    def __init__(self, gate=False, shot=True):
        self.calls = []; self.gate = gate; self.shot = shot
    def __call__(self, action, _scope="", **kw):
        self.calls.append((action, _scope, kw))
        out = {"ok": True, "engine": "cdp-chrome",
               "page": {"url": "https://example.com/results",
                        "title": "Results", "text": "trains found"},
               "receipt": {"hash": "abc123receipt456", "prev": "x",
                           "steps": len(self.calls)}}
        if self.gate and action == "click":
            out["needs_confirm"] = True
            out["confirm_label"] = "Pay now"
        if action == "screenshot" and self.shot:
            out["screenshot_png_b64"] = PNG
            out["screenshot_file"] = "shot-deadbeef1234.png"
        if action == "extract":
            out["extract"] = {"text": "trains found"}
        return out
class BrowserRunner(unittest.TestCase):
    def setUp(self):
        self._real, self._eng = app._browser_real, app._browser_engine
        app.register_browser_delegate_runner(
            app._browser_delegate_real_runner)
    def tearDown(self):
        app._browser_real, app._browser_engine = self._real, self._eng
        app.register_browser_delegate_runner(
            app._browser_delegate_real_runner)
    def fake(self, **kw):
        f = FakeEngine(**kw); app._browser_real = f
        app._browser_engine = lambda: "cdp-chrome"; return f
    def test_default_runner_registered_status(self):
        st = app.browser_delegate_status(me())
        self.assertTrue(st["runner_registered"])
        self.assertEqual(st["runner_kind"], "cdp-chrome")
    def test_full_flow_screenshot_session_proof(self):
        f = self.fake(); m = me()
        out = app.browser_delegate_enqueue(
            m, "search for trains on example.com", now=DAY)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertEqual(row["state"], "done", row["receipt"])
        self.assertTrue(row["receipt"]["external"])
        self.assertIn("shot-deadbeef1234.png",
                      row["receipt"]["proof_ref"])
        self.assertTrue(app.delegate_verify_receipt(
            m, row["id"])["valid"])
        proof = [a for a in m["artifacts"]
                 if a["kind"] == "browser-delegate-proof"]
        self.assertEqual(len(proof), 1)
        body = json.loads(proof[0]["content"])
        self.assertTrue(body["external_executed"])
        self.assertEqual(len(body["screenshot_sha256"]), 64)
        self.assertEqual(body["engine_receipt_hash"],
                         "abc123receipt456")
        scopes = {c[1] for c in f.calls}
        self.assertEqual(len(scopes), 1)
        self.assertTrue(list(scopes)[0].startswith(
            "browser-delegate:"))
        self.assertIn("screenshot", [c[0] for c in f.calls])
    def test_checkpoint_submit_confirmed_only_when_approved(self):
        f = self.fake(); m = me("delegate")
        out = app.browser_delegate_enqueue(
            m, "open https://shop.example.com and submit the form",
            now=DAY)
        app.delegate_transition(m, out["row"]["id"], "approve",
                                now=DAY)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertEqual(row["state"], "done", row["receipt"])
        submits = [c for c in f.calls if c[0] == "submit"]
        self.assertTrue(submits[0][2]["_confirmed"])
    def test_handoff_never_typed_not_done(self):
        f = self.fake(); m = me("delegate")
        out = app.browser_delegate_enqueue(
            m, "open https://example.com and log in with password",
            now=DAY)
        app.delegate_transition(m, out["row"]["id"], "approve",
                                now=DAY)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertNotEqual(row["state"], "done")
        self.assertIn("browser_handoff_required",
                      row["receipt"]["summary"])
        self.assertNotIn("type", [c[0] for c in f.calls])
    def test_engine_unavailable_named_no_external(self):
        app._browser_engine = lambda: "fetch-fallback"
        m = me()
        app.browser_delegate_enqueue(
            m, "search for trains on example.com", now=DAY)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertNotEqual(row["state"], "done")
        self.assertIn("browser_engine_unavailable",
                      row["receipt"]["summary"])
        self.assertFalse(row["receipt"]["external"])
    def test_confirm_gate_not_bypassed(self):
        self.fake(gate=True); m = me()
        app.browser_delegate_enqueue(
            m, "open https://example.com then click \"Prices\"",
            now=DAY)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertNotEqual(row["state"], "done")
        self.assertIn("browser_confirm_gate",
                      row["receipt"]["summary"])
    def test_missing_screenshot_no_proof_not_done(self):
        self.fake(shot=False); m = me()
        app.browser_delegate_enqueue(
            m, "search for trains on example.com", now=DAY)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertNotEqual(row["state"], "done")
        self.assertIn("browser_proof_invalid",
                      row["receipt"]["summary"])
    def test_scope_isolation_and_forged_home_cannot_mint(self):
        a, b = me(sid="scope-a"), me(sid="scope-b")
        self.assertNotEqual(app._browser_delegate_scope(a),
                            app._browser_delegate_scope(b))
        self.assertNotIn("owner", app._browser_delegate_scope(a))
        a["browser_runner"] = "evil"
        a["settings"]["browser_runner"] = "evil"
        self.assertIs(app._BROWSER_DELEGATE_RUNNER[0],
                      app._browser_delegate_real_runner)
if __name__ == "__main__":
    unittest.main()
