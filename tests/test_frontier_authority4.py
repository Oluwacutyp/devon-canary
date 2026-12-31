"""frontier-authority4: single-row verify-only run."""
import base64, os, sys, tempfile, unittest
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
DAY = datetime(2026, 12, 31, 9, 0)
PNG = base64.b64encode(b"\x89PNG-fake-pixel-bytes").decode()
def me(auth="delegate", sid="scope-a"):
    return {"settings": {"proactive": True, "authority": auth},
            "tasks": [], "reminders": [], "delegate_ledger": [],
            "artifacts": [], "identity": {"name": "A"},
            "facts": [], "scope_id": sid}
class FakeEngine:
    def __init__(self, wall=True):
        self.calls = []; self.wall = wall
    def __call__(self, action, _scope="", **kw):
        self.calls.append((action, _scope, kw))
        if self.wall:
            page = {"url": "https://example.com/login",
                    "title": "Log in", "text": "Log in Password",
                    "forms": [{"has_password": True}]}
        else:
            page = {"url": "https://example.com/dashboard",
                    "title": "Dashboard", "text": "Welcome back"}
        out = {"ok": True, "engine": "cdp-chrome", "page": page,
               "receipt": {"hash": "abc123receipt456",
                           "prev": "x", "steps": len(self.calls)}}
        if action == "screenshot":
            out["screenshot_png_b64"] = PNG
            out["screenshot_file"] = "shot-deadbeef1234.png"
        if action == "extract":
            out["extract"] = {"text": page["text"]}
        return out
class VerifyOnly(unittest.TestCase):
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
    def waiting_with_others(self, m, f):
        """Handoff waiting; two unrelated queued rows ahead."""
        a = app.delegate_enqueue(m, "Draft the plan",
                                 now=DAY)["row"]
        b = app.delegate_enqueue(m, "Draft the budget outline",
                                 now=DAY)["row"]
        out = app.browser_delegate_enqueue(
            m, "open https://example.com and log in with password",
            now=DAY)
        rid = out["row"]["id"]
        app.delegate_transition(m, rid, "approve", now=DAY)
        # drive only the handoff row into waiting_owner
        app.delegate_verify_row(m, rid, now=DAY)
        rows = {r["id"]: r for r in app._delegate_rows(m)}
        assert rows[rid]["browser_handoff"]["state"] == \
            "waiting_owner", rows[rid]
        assert rows[a["id"]]["state"] == "queued"
        assert rows[b["id"]]["state"] == "queued"
        return rid, a["id"], b["id"]
    def assert_others_untouched(self, m, others):
        rows = {r["id"]: r for r in app._delegate_rows(m)}
        for oid in others:
            self.assertEqual(rows[oid]["state"], "queued")
            self.assertEqual(rows[oid].get("attempts") or 0, 0)
            self.assertNotIn("receipt", rows[oid])
        return rows
    def test_only_id_runs_exactly_one_regardless_position(self):
        m = me("prepare")
        ids = [app.delegate_enqueue(m, t, now=DAY)["row"]["id"]
               for t in ("Draft the plan",
                         "Draft the budget outline",
                         "Draft the roadmap")]
        out = app.delegate_run(m, now=DAY, limit=3,
                               only_id=ids[2])
        self.assertTrue(out["verify_only"])
        self.assertEqual([r["id"] for r in out["ran"]], [ids[2]])
        rows = app._delegate_rows(m)
        self.assertEqual([r["id"] for r in rows], ids)  # order kept
        self.assertEqual([r["state"] for r in rows],
                         ["queued", "queued", "done"])
        self.assertTrue(app.delegate_verify_receipt(
            m, ids[2])["valid"])
    def test_only_id_refusals_run_nothing_mint_nothing(self):
        m = me("prepare")
        rid = app.delegate_enqueue(m, "Draft the plan",
                                   now=DAY)["row"]["id"]
        for ref, reason in ((rid[:4], "not_found_exact_id"),
                            ("Draft the plan", "not_found_exact_id"),
                            ("d-nope0000", "not_found_exact_id"),
                            ("", "not_found_exact_id")):
            out = app.delegate_verify_row(m, ref, now=DAY)
            self.assertEqual(out["ran"], [])
            self.assertEqual(out["reason"], reason)
        row = app._delegate_rows(m)[0]
        self.assertEqual(row["state"], "queued")
        self.assertNotIn("receipt", row)
        # non-queued refused
        app.delegate_run(m, now=DAY, only_id=rid)
        out = app.delegate_verify_row(m, rid, now=DAY)
        self.assertEqual(out["reason"], "not_queued")
        self.assertEqual(out["state"], "done")
        # forged duplicate ids are clean re-id'd, so verify
        # still runs exactly the named row, twin untouched
        m2 = me("prepare")
        r2 = app.delegate_enqueue(m2, "Draft the plan",
                                  now=DAY)["row"]
        m2["delegate_ledger"].append(dict(r2))
        out = app.delegate_verify_row(m2, r2["id"], now=DAY)
        self.assertEqual([r["id"] for r in out["ran"]],
                         [r2["id"]])
        rows2 = app._delegate_rows(m2)
        self.assertEqual(len(rows2), 2)
        self.assertNotEqual(rows2[0]["id"], rows2[1]["id"])
        self.assertEqual(rows2[1]["state"], "queued")
    def test_chat_checkpoint_verify_only(self):
        f = self.fake(wall=True); m = me()
        rid, a, b = self.waiting_with_others(m, f)
        f.wall = False
        reply, tool = app.delegate_chat(
            m, "handoff done checkpoint " + rid,
            "handoff done checkpoint " + rid)
        self.assertEqual(tool, "authority.handoff_done")
        self.assertIn("verified", reply)
        self.assertIn("verify-only", reply)
        rows = self.assert_others_untouched(m, [a, b])
        self.assertEqual(rows[rid]["state"], "done")
    def test_chat_browser_handoff_verify_only_wall_present(self):
        f = self.fake(wall=True); m = me()
        rid, a, b = self.waiting_with_others(m, f)
        reply, tool = app.delegate_chat(
            m, "browser handoff done " + rid,
            "browser handoff done " + rid)
        self.assertEqual(tool, "delegate.browser_handoff")
        self.assertIn("not completed yet", reply)
        rows = self.assert_others_untouched(m, [a, b])
        self.assertEqual(rows[rid]["browser_handoff"]["state"],
                         "waiting_owner")
    def test_owner_door_verify_only(self):
        f = self.fake(wall=True)
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        sid = app.chat("hello")["state"]["session"]
        home = app.load_home()
        scope, _owner = app.scope_of(sid, "")
        m = app._me_of(home, scope)
        m["delegate_ledger"] = []; m["scope_id"] = "scope-a"
        m.setdefault("settings", {})["authority"] = "delegate"
        rid, a, b = self.waiting_with_others(m, f)
        app.save_home(home)
        f.wall = False
        st = app.authority_action("handoff_done", sid, "", rid)
        cr = st["checkpoint_result"]
        self.assertEqual(cr["verification"], "verified_done")
        self.assertTrue(cr["verify_only"])
        self.assertEqual(cr["ran"], [rid])
        home = app.load_home(); m2 = app._me_of(home, scope)
        self.assert_others_untouched(m2, [a, b])
    def test_card_resume_verify_only(self):
        f = self.fake(wall=True); m = me()
        rid, a, b = self.waiting_with_others(m, f)
        f.wall = False
        home = {"scopes": {"owner": m}}
        load, save, scope_of = (app.load_home, app.save_home,
                                app.scope_of)
        app.load_home = lambda: home
        app.save_home = lambda h: None
        app.scope_of = lambda s, k: ("owner", True)
        try:
            out = app.browser_action("resume")
        finally:
            app.load_home, app.save_home = load, save
            app.scope_of = scope_of
        self.assertTrue(out["ok"], out)
        self.assertTrue(out["delegate_result"]["verify_only"])
        self.assertEqual(out["delegate_result"]["ran"], [rid])
        self.assert_others_untouched(m, [a, b])
    def test_queue_run_still_multi_row(self):
        m = me("prepare")
        for t in ("Draft the plan", "Draft the budget outline"):
            app.delegate_enqueue(m, t, now=DAY)
        reply, tool = app.delegate_chat(
            m, "run delegate queue", "run delegate queue")
        self.assertEqual(tool, "delegate.run")
        self.assertEqual([r["state"] for r in
                          app._delegate_rows(m)],
                         ["done", "done"])
    def test_verify_only_regates_authority_and_expiry(self):
        m = me("prepare")
        rid = app.delegate_enqueue(m, "Draft the plan",
                                   now=DAY)["row"]["id"]
        m["settings"]["authority"] = "observe"
        out = app.delegate_verify_row(m, rid, now=DAY)
        self.assertEqual(out["ran"][0]["state"],
                         "waiting_approval")
        # expired approval sweeps before verify run
        m2 = me()
        row = app.delegate_enqueue(m2, "Pay rent",
                                   now=DAY)["row"]
        app.authority_decide(m2, row["id"], "approve", now=DAY,
                             exact=True)
        later = DAY + timedelta(hours=73)
        out = app.delegate_verify_row(m2, row["id"], now=later)
        # expiry sweep: stale consent runs nothing at all
        self.assertEqual(out["ran"], [])
        self.assertEqual(out.get("approval_expired"),
                         [row["id"]])
        self.assertEqual(app._delegate_rows(m2)[0]["state"],
                         "waiting_approval")
    def test_runner_enqueued_row_kept_not_run(self):
        m = me("prepare")
        a = app.delegate_enqueue(m, "Draft the plan",
                                 now=DAY)["row"]["id"]
        b = app.delegate_enqueue(m, "Draft the budget outline",
                                 now=DAY)["row"]["id"]
        def runner(me_, row):
            app.delegate_enqueue(me_, "Draft the roadmap",
                                 now=DAY)
            return {"ok": True, "summary": "did one"}
        out = app.delegate_verify_row(m, b, runner=runner,
                                      now=DAY)
        self.assertEqual([r["id"] for r in out["ran"]], [b])
        rows = app._delegate_rows(m)
        self.assertEqual([(r["text"], r["state"]) for r in rows],
                         [("Draft the plan", "queued"),
                          ("Draft the budget outline", "done"),
                          ("Draft the roadmap", "queued")])
        self.assertEqual(rows[0]["id"], a)
    def test_status_names_verify_only(self):
        st = app.authority_checkpoint_status()
        self.assertEqual(st["version"], "approval-checkpoints-v3")
        self.assertTrue(st["verify_only_single_row"])
        self.assertFalse(st["live"])
if __name__ == "__main__":
    unittest.main()
