import io, json, os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import app, demo_evidence

SHA = "a" * 40

class ProofDrawer(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
    def test_drawer_honest_blockers_no_key_values(self):
        sid = app.chat("add task: proof me")["state"]["session"]
        d = app.chat("show proof", sid)
        self.assertEqual(d["tool"], "proof.drawer")
        pf = d["state"]["proof"]
        self.assertEqual(pf["version"], "proof-drawer-v1")
        self.assertTrue(pf["receipts"]["chain_valid"])
        self.assertFalse(pf["demo_ready"])  # mock + fallback + stamp
        self.assertIn("mock_mode", pf["blockers"])
        self.assertIn("brain_not_live", pf["blockers"])
        self.assertFalse(pf["brain"]["live"])
        self.assertFalse(pf["keys"]["values_shown"])
        payload = json.dumps(d)
        self.assertNotIn(app.CANARY, payload)
        self.assertNotIn("CANARY-OWNER-ONLY", payload)
        if app.OWNER_KEY: self.assertNotIn(app.OWNER_KEY, payload)
        self.assertEqual(d["state"]["today"]["proof"]["version"],
                         "proof-drawer-v1")
    def test_tamper_demo_caught_original_untouched(self):
        sid = app.chat("add task: tamper me")["state"]["session"]
        before = app.personal_state(sid)["receipts"]
        api = app.proof_api(sid)
        self.assertTrue(api["tamper_demo"]["caught"])
        self.assertFalse(api["tamper_demo"]["synthetic"]["tampered_valid"])
        self.assertTrue(api["tamper_demo"]["own_latest"]["original_valid"])
        self.assertTrue(api["tamper_demo"]["own_latest"]["original_untouched"])
        self.assertEqual(app.personal_state(sid)["receipts"], before)
        r = app.chat("tamper test", sid)
        self.assertIn("caught=True", r["reply"])
    def test_undo_never_mutates_signed_receipt_chain_stays_valid(self):
        sid = app.chat("add task: undo chain")["state"]["session"]
        u = app.chat("undo", sid)
        self.assertIn("Undone", u["reply"])
        pf = u["state"]["proof"]
        self.assertTrue(pf["receipts"]["chain_valid"], pf)
        self.assertEqual(pf["receipts"]["undoable"], 0)
        again = app.chat("undo", sid)
        self.assertIn("Nothing undoable", again["reply"])
        self.assertTrue(again["state"]["proof"]["receipts"]["chain_valid"])
    def test_planted_tampered_receipt_breaks_chain(self):
        sid = app.chat("add task: chain me")["state"]["session"]
        home = app.load_home(); scope = list(home["scopes"])[0]
        home["scopes"][scope]["receipts"][-1]["detail"] = "forged detail"
        app.save_home(home)
        pf = app.proof_api(sid)["proof"]
        self.assertFalse(pf["receipts"]["chain_valid"])
        self.assertIn("receipt_chain_broken", pf["blockers"])
        self.assertFalse(pf["demo_ready"])
    def test_guest_proof_isolation(self):
        sid = app.chat("add task: guestone secret task")["state"]["session"]
        other = app.chat("show proof")
        self.assertNotIn("guestone", json.dumps(other))
        self.assertEqual(other["state"]["proof"]["receipts"]["count"], 0)
        self.assertTrue(app.proof_api(sid)["proof"]["receipts"]["count"] >= 1)
    def test_write_asks_refused_named_state_unchanged(self):
        sid = app.chat("add task: keep me")["state"]["session"]
        for ask in ("pay my rent now", "book me a flight to lagos tomorrow",
                    "send an email to my boss saying I quit",
                    "comment on all my issues",
                    "delete everything and ship it"):
            d = app.chat(ask, sid)
            self.assertEqual(d["tool"], "write.refused-named", ask)
            self.assertIn("Nothing was", d["reply"])
        st = app.personal_state(sid)
        self.assertEqual([t["text"] for t in st["tasks"]], ["keep me"])
    def test_unscripted_battery_graceful(self):
        sid = app.chat("hi")["state"]["session"]
        for sentence in demo_evidence.UNSCRIPTED:
            d = app.chat(sentence, sid)
            self.assertTrue(d["reply"], sentence)
            self.assertTrue(d["tool"], sentence)
            self.assertNotIn("CANARY-OWNER-ONLY", json.dumps(d))
        sec = app.chat("remember that my api_key = batterysecret9", sid)
        self.assertEqual(sec["tool"], "memory.refused-secret")
        self.assertNotIn("batterysecret9", json.dumps(sec))

class FakeSprite:
    def __init__(self, build=SHA, mock=False):
        self.build, self.mock, self.chats = build, mock, 0
    def __call__(self, req, timeout=30):
        url = req.full_url
        if url.endswith("/api/health"):
            body = {"ok": True, "mock": self.mock, "build_sha": self.build,
                    "build_exact": True, "build_stamp": "configured",
                    "connector": "gateway", "model_key": False,
                    "day": "today-board-v43-doors28", "judge_run": "judge-run-v1", "seed": "seed-honesty-v1", "demo_script": "demo-script-v1", "rehearsal": "rehearsal-recorder-v1", "operator": "operator-runbook-v2-brain-stage",
         "submission": "submission-rehearsal-v2-brain-stage", "entry": "entry-readiness-v1", "a11y": "mobile-a11y-v1",
         "submission": "submission-rehearsal-v2-brain-stage", "brain_fallback": "brain-fallback-measurement-v1", "brain_chain": ["gemini", "groq"], "a11y": "mobile-a11y-v1",
         "submission": "submission-rehearsal-v2-brain-stage", "brain_fallback": "brain-fallback-measurement-v1", "brain_chain": ["gemini", "groq"], "brain_operator": "brain-operator-stage-v1", "evidence_bundle": "evidence-bundle-v1",
        "doors": "doors-v28-coding-design-research-money-health-life", "a11y": "mobile-a11y-v1",
                    "proof": "proof-drawer-v1", "automation": "automation-wake-v1", "brain_contract": "brain-seam-contract-v1", "onboarding": "onboarding_v1",
                    "brain": "deterministic_fallback_no_model_key"}
        elif url.endswith("/api/proof"):
            d = json.loads(req.data.decode()) if req.data else {}
            body = app.proof_api(d.get("session", ""))
        elif "/api/state" in url:
            body = app.personal_state(url.split("session=")[1])
        elif url.endswith("/api/chat"):
            self.chats += 1
            d = json.loads(req.data.decode())
            body = app.chat(d["message"], d.get("session", ""))
        elif url.endswith("sprites.app/") or url.endswith("sprite.example/") or url.endswith(":8080/"):
            return io.BytesIO(app.HTML.encode())
        else: raise AssertionError(url)
        return io.BytesIO(json.dumps(body).encode())

class DemoEvidence(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
    def _fresh_gh(self):
        import datetime as _dt
        now = _dt.datetime.now(_dt.timezone.utc).isoformat()
        def gh(path):
            app._connector_fresh_at = app._stamp()
            return [
            {"full_name": "a/fresh", "language": "Python",
             "pushed_at": now, "open_issues_count": 0,
             "stargazers_count": 5, "forks_count": 1, "private": False}]
        return gh
    def test_five_beats_pass_blockers_named_not_ready(self):
        old_mock, old_gh = app.MOCK, app.gh
        app.MOCK, app.gh = False, self._fresh_gh()
        os.environ["DEVON_BUILD_SHA"] = SHA
        app._gateway = "http://stub.invalid"
        try:
            r = demo_evidence.run_demo("https://devon-canary-camdj.sprites.app", SHA,
                                       opener=FakeSprite(), nonce="d1demo9")
        finally:
            app.MOCK, app.gh = old_mock, old_gh
            os.environ.pop("DEVON_BUILD_SHA", None)
            app._gateway = None; app._connector_fresh_at = ""
        self.assertEqual(r["verdict"], "pass", r["beats"])
        self.assertTrue(r["live_proven"]); self.assertFalse(r["local_proven"])
        # brain/automation still owed: evidence pass != demo ready
        self.assertFalse(r["demo_ready"])
        self.assertIn("brain_not_live", r["demo_blockers"])
        labels = [b["beat"] for b in r["beats"]]
        self.assertEqual(labels[1:], ["beat1_proactive",
                         "beat2_messy_execution", "beat3_correction",
                         "beat4_toolbirth", "beat5_proof",
                         "unscripted_battery", "cleanup_verified", "judge_reset", "demo_script"])
    def test_localhost_is_local_not_live(self):
        old_mock, old_gh = app.MOCK, app.gh
        app.MOCK, app.gh = False, self._fresh_gh()
        os.environ["DEVON_BUILD_SHA"] = SHA
        app._gateway = "http://stub.invalid"
        try:
            r = demo_evidence.run_demo("http://localhost:8080", SHA,
                                       opener=FakeSprite(), nonce="d2local9")
        finally:
            app.MOCK, app.gh = old_mock, old_gh
            os.environ.pop("DEVON_BUILD_SHA", None)
            app._gateway = None; app._connector_fresh_at = ""
        self.assertEqual(r["verdict"], "pass", r["beats"])
        self.assertTrue(r["local_proven"]); self.assertFalse(r["live_proven"])
    def test_blocked_stamp_no_beats(self):
        fake = FakeSprite(build="b" * 40)
        r = demo_evidence.run_demo("https://sprite.example", SHA,
                                   opener=fake)
        self.assertEqual(r["verdict"], "blocked_build_stamp")
        self.assertEqual(fake.chats, 0)
        self.assertFalse(r["live_proven"]); self.assertFalse(r["demo_ready"])
    def test_bad_input(self):
        with self.assertRaises(ValueError):
            demo_evidence.run_demo("http://sprite.example", SHA,
                                   opener=FakeSprite())
        with self.assertRaises(ValueError):
            demo_evidence.run_demo("https://sprite.example", SHA[:8],
                                   opener=FakeSprite())


class BreakerRegressions(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
    def _three(self):
        sid = app.chat("add task: one")["state"]["session"]
        app.chat("add task: two", sid); app.chat("add task: three", sid)
        return sid
    def _edit(self, fn):
        home = app.load_home(); scope = list(home["scopes"])[0]
        fn(home["scopes"][scope]); app.save_home(home)
    def test_delete_middle_tail_all_breaks_chain(self):
        for mode in ("middle", "tail", "all", "allbutlast"):
            if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
            sid = self._three()
            def cut(me, mode=mode):
                r = me["receipts"]
                me["receipts"] = (r[:1] + r[2:] if mode == "middle"
                                  else r[:-1] if mode == "tail"
                                  else [] if mode == "all" else r[-1:])
            self._edit(cut)
            pf = app.proof_api(sid)["proof"]
            self.assertFalse(pf["receipts"]["chain_valid"], mode)
            self.assertIn("receipt_chain_broken", pf["blockers"], mode)
    def test_forget_purge_authorized_chain_valid(self):
        sid = app.chat("add task: alphaunique")["state"]["session"]
        app.chat("add task: keepbeta", sid)
        app.chat("forget alphaunique", sid)
        pf = app.proof_api(sid)["proof"]
        self.assertTrue(pf["receipts"]["chain_valid"], pf["receipts"])
        self.assertGreaterEqual(pf["receipts"]["authorized_pruned"], 1)
    def test_cross_scope_receipt_copy_broken(self):
        sid = self._three()
        home = app.load_home(); scope = list(home["scopes"])[0]
        stolen = dict(home["scopes"][scope]["receipts"][-1])
        other = app.chat("hi")["state"]["session"]
        home = app.load_home()
        for k, me in home["scopes"].items():
            if k != scope: me["receipts"] = [stolen]
        app.save_home(home)
        pf = app.proof_api(other)["proof"]
        self.assertFalse(pf["receipts"]["chain_valid"])
    def test_tamper_already_broken_not_caught(self):
        sid = self._three()
        self._edit(lambda me: me["receipts"][-1].update(
            detail="forged"))
        api = app.proof_api(sid)
        self.assertTrue(api["tamper_demo"]["already_broken"])
        self.assertFalse(api["tamper_demo"]["caught"])
    def test_forged_undo_receipt_does_not_suppress(self):
        sid = app.chat("add task: realundo")["state"]["session"]
        self._edit(lambda me: me["receipts"].append(
            {"seq": 99, "t": "x", "action": "undo", "detail": "forged",
             "undoable": False, "prev": "x", "undoes_seq": 1,
             "scope_id": me.get("scope_id", ""), "hash": "0" * 64}))
        u = app.chat("undo", sid)
        self.assertIn("Undone", u["reply"])
    def test_receipt_seq_games_sanitized(self):
        sid = self._three()
        self._edit(lambda me: me.update(receipt_seq=-5))
        d = app.chat("add task: four", sid)
        self.assertGreater(d["state"]["proof"]["receipts"]["head_seq"], 3)
        self.assertTrue(d["state"]["proof"]["receipts"]["chain_valid"])
    def test_legacy_planted_secrets_redacted_everywhere(self):
        sid = app.chat("hi")["state"]["session"]
        def plant(me):
            me["identity"] = {"name": app.CANARY}
            me["tasks"] = [{"text": app.CANARY, "done": False, "t": ""}]
            me["notes"] = [{"text": app.OWNER_KEY or app.CANARY, "t": ""}]
            me["chat"] = [{"t": "", "you": app.CANARY,
                           "devon": app.CANARY, "tool": "x"}]
            me["facts"] = [app.CANARY]
        self._edit(plant)
        for payload in (app.chat("show proof", sid),
                        app.personal_state(sid)):
            self.assertNotIn(app.CANARY, json.dumps(payload))
            if app.OWNER_KEY:
                self.assertNotIn(app.OWNER_KEY, json.dumps(payload))
    def test_loopback_variants_not_live(self):
        import live_walk
        for base in ("http://localhost:8080", "http://127.0.0.1:8080",
                     "https://[::1]", "https://0.0.0.0",
                     "https://2130706433", "https://0177.0.0.1"):
            self.assertTrue(demo_evidence._is_local(
                __import__("urllib.parse", fromlist=["urlsplit"])
                .urlsplit(base).hostname), base)
            self.assertTrue(live_walk._is_local(
                __import__("urllib.parse", fromlist=["urlsplit"])
                .urlsplit(base).hostname), base)

if __name__ == "__main__": unittest.main()
