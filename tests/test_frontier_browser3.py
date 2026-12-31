"""frontier-browser3: owner takeover handoff completion."""
import base64, json, os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
DAY = datetime(2026, 12, 31, 9, 0)
PNG = base64.b64encode(b"\x89PNG-fake-pixel-bytes").decode()
def me(auth="delegate", sid="scope-a"):
    return {"settings": {"proactive": True, "authority": auth},
            "tasks": [], "reminders": [], "delegate_ledger": [],
            "artifacts": [], "identity": {"name": "A"}, "facts": [],
            "scope_id": sid}
class FakeEngine:
    """wall=True until owner completes takeover (test flips it)."""
    def __init__(self, wall=True, shot=True):
        self.calls = []; self.wall = wall; self.shot = shot
    def __call__(self, action, _scope="", **kw):
        self.calls.append((action, _scope, kw))
        if self.wall:
            page = {"url": "https://example.com/login",
                    "title": "Log in",
                    "text": "Log in Password",
                    "forms": [{"has_password": True}]}
        else:
            page = {"url": "https://example.com/dashboard",
                    "title": "Dashboard", "text": "Welcome back"}
        out = {"ok": True, "engine": "cdp-chrome", "page": page,
               "receipt": {"hash": "abc123receipt456",
                           "prev": "x", "steps": len(self.calls)}}
        if action == "screenshot" and self.shot:
            out["screenshot_png_b64"] = PNG
            out["screenshot_file"] = "shot-deadbeef1234.png"
        if action == "extract":
            out["extract"] = {"text": page["text"]}
        return out
class Handoff(unittest.TestCase):
    def setUp(self):
        self._real, self._eng = app._browser_real, app._browser_engine
        app.register_browser_delegate_runner(
            app._browser_takeover_runner)
    def tearDown(self):
        app._browser_real, app._browser_engine = self._real, self._eng
        app.register_browser_delegate_runner(
            app._browser_takeover_runner)
    def fake(self, **kw):
        f = FakeEngine(**kw); app._browser_real = f
        app._browser_engine = lambda: "cdp-chrome"; return f
    def waiting(self, m, f):
        out = app.browser_delegate_enqueue(
            m, "open https://example.com and log in with password",
            now=DAY)
        app.delegate_transition(m, out["row"]["id"], "approve",
                                now=DAY)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        return out["row"]["id"], row
    def test_handoff_waits_owner_persisted_no_typing(self):
        f = self.fake(); m = me()
        rid, row = self.waiting(m, f)
        self.assertEqual(row["state"], "blocked")
        self.assertEqual(row["reason"],
                         "browser_handoff_required")
        self.assertEqual(row["browser_handoff"]["state"],
                         "waiting_owner")
        self.assertEqual(row["browser_handoff"]["host"],
                         "example.com")
        self.assertIn("takeover", [c[0] for c in f.calls])
        self.assertNotIn("type", [c[0] for c in f.calls])
        # survives a clean round-trip (persisted home reload)
        rows = app._delegate_rows(m)
        self.assertEqual(rows[0]["browser_handoff"]["state"],
                         "waiting_owner")
        st = app.browser_delegate_status(m)
        self.assertEqual(len(st["waiting_handoff"]), 1)
        self.assertEqual(st["runner_kind"], "cdp-chrome")
    def test_attestation_alone_wall_still_present_not_done(self):
        f = self.fake(wall=True); m = me()
        rid, _ = self.waiting(m, f)
        out = app.browser_handoff_complete(m, rid, now=DAY)
        self.assertTrue(out["ok"])
        self.assertEqual(out["state"], "queued")  # queues only
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertNotEqual(row["state"], "done")
        self.assertIn("browser_handoff_still_required",
                      row["receipt"]["summary"])
        self.assertEqual(row["browser_handoff"]["state"],
                         "waiting_owner")  # back to waiting
        self.assertFalse(row["receipt"]["external"])
    def test_owner_completion_verified_resumes_done_proof(self):
        f = self.fake(wall=True); m = me()
        rid, _ = self.waiting(m, f)
        f.wall = False  # owner completed login in session
        text, kind = app.delegate_chat(
            m, "browser handoff done " + rid,
            "browser handoff done " + rid)
        self.assertEqual(kind, "delegate.browser_handoff")
        self.assertIn("verified", text)
        row = app._delegate_rows(m)[0]
        self.assertEqual(row["state"], "done", row["receipt"])
        self.assertTrue(row["receipt"]["external"])
        self.assertIn("browser-handoff:",
                      row["receipt"]["proof_ref"])
        self.assertTrue(app.delegate_verify_receipt(
            m, rid)["valid"])
        proof = [a for a in m["artifacts"]
                 if a["kind"] == "browser-handoff-proof"]
        self.assertEqual(len(proof), 1)
        body = json.loads(proof[0]["content"])
        self.assertTrue(body["wall_verified_gone"])
        self.assertTrue(body["owner_completed"])
        self.assertEqual(len(body["screenshot_sha256"]), 64)
        actions = [c[0] for c in f.calls]
        self.assertIn("resume", actions)
        self.assertNotIn("type", actions)
        scopes = {c[1] for c in f.calls}
        self.assertEqual(len(scopes), 1)  # same delegate session
    def test_forged_handoff_record_dropped(self):
        m = me()
        out = app.browser_delegate_enqueue(
            m, "search for trains on example.com", now=DAY)
        m["delegate_ledger"][0]["browser_handoff"] = {
            "state": "owner_completed", "step": 0,
            "host": "example.com"}
        rows = app._delegate_rows(m)
        self.assertNotIn("browser_handoff", rows[0])
        res = app.browser_handoff_complete(
            m, out["row"]["id"], now=DAY)
        self.assertFalse(res["ok"])
    def test_complete_without_waiting_or_approval_refused(self):
        f = self.fake(); m = me()
        out = app.browser_delegate_enqueue(
            m, "open https://example.com and log in with password",
            now=DAY)
        res = app.browser_handoff_complete(
            m, out["row"]["id"], now=DAY)
        self.assertFalse(res["ok"])  # not waiting yet
        self.assertEqual(res["reason"], "no_waiting_handoff")
    def test_missing_screenshot_on_resume_not_done(self):
        f = self.fake(wall=True); m = me()
        rid, _ = self.waiting(m, f)
        f.wall = False; f.shot = False
        app.browser_handoff_complete(m, rid, now=DAY)
        row = app.delegate_run(m, now=DAY)["ran"][0]
        self.assertNotEqual(row["state"], "done")
        self.assertIn("browser_proof_invalid",
                      row["receipt"]["summary"])
    def test_status_and_brief_surface_waiting(self):
        f = self.fake(); m = me()
        rid, _ = self.waiting(m, f)
        text, _ = app.delegate_chat(
            m, "browser delegate status",
            "browser delegate status")
        self.assertIn("waiting on you", text)
        self.assertIn("browser handoff done " + rid, text)
        b = app.frontier_brief(m, now=DAY)
        self.assertEqual(
            len(b["browser_delegate"]["waiting_handoff"]), 1)
    def test_wall_detection_generic(self):
        self.assertTrue(app._browser_wall_present(
            {"url": "https://x.example.com/login", "text": ""}))
        self.assertTrue(app._browser_wall_present(
            {"url": "https://x.example.com/", "captcha": True}))
        self.assertFalse(app._browser_wall_present(
            {"url": "https://x.example.com/dashboard",
             "text": "Welcome, change password in settings"}))
if __name__ == "__main__":
    unittest.main()
