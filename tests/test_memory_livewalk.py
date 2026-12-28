import io, json, os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import app, live_walk

class MemorySurface(unittest.TestCase):
    def setUp(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")  # order-proof
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
    def test_provenance_why_forget(self):
        sid = app.chat("my name is Ada")["state"]["session"]
        app.chat("i live in Ikere", sid)
        app.chat("remember that my dog is Bingo", sid)
        know = app.chat("what do you know about me?", sid)
        self.assertIn("name: Ada", know["reply"]); self.assertIn("since", know["reply"])
        self.assertIn("Bingo", know["reply"])
        mem = know["state"]["memory"]
        self.assertTrue(mem["facts"][0]["since"]); self.assertEqual(
            mem["facts"][0]["source"], "taught")
        why = app.chat("why do you know my city?", sid)
        self.assertEqual(why["tool"], "memory.why"); self.assertIn("Ikere", why["reply"])
        again = app.chat("remember that my dog is Bingo", sid)
        self.assertIn("already remember", again["reply"])
        self.assertEqual(len(again["state"]["facts"]), 1)
        app.chat("forget Bingo", sid)
        self.assertNotIn("Bingo", app.chat("what do you know about me?", sid)["reply"])
        self.assertNotIn("Bingo", str(app.personal_state(sid)["chat"]))
        app.chat("i live in Lagos", sid); app.chat("forget my city", sid)
        who = app.chat("who am i", sid)["reply"]
        self.assertNotIn("Lagos", who); self.assertNotIn("Ikere", who)
    def test_legacy_fact_and_forget_everything(self):
        sid = app.chat("hi")["state"]["session"]
        home = app.load_home(); scope = [k for k in home["scopes"]][0]
        home["scopes"][scope]["facts"] = ["legacy bare fact"]
        home["scopes"][scope]["identity"] = {"name": "Old"}
        app.save_home(home)
        know = app.chat("what do you know about me?", sid)
        self.assertIn("before provenance", know["reply"])
        self.assertEqual(know["state"]["facts"], ["legacy bare fact"])
        app.chat("forget everything about me", sid)
        st = app.personal_state(sid)
        self.assertEqual(st["facts"], []); self.assertEqual(st["identity"], {})
        self.assertNotIn("legacy bare fact", str(st))
    def test_why_unknown_honest(self):
        r = app.chat("why do you know my city?")
        self.assertIn("don't have that stored", r["reply"])

SHA = "a" * 40
class FakeSprite:
    """In-process sprite: routes harness calls into app.chat/health shape."""
    def __init__(self, build=SHA, exact=True, mock=False):
        self.build, self.exact, self.mock, self.chats = build, exact, mock, 0
    def __call__(self, req, timeout=30):
        url = req.full_url
        if url.endswith("/api/health"):
            body = {"ok": True, "mock": self.mock, "build_sha": self.build,
                    "build_exact": self.exact, "build_stamp": "configured", "connector": "gateway",
                    "model_key": False, "memory": "provenance-v1", "day": "today-board-v47-doors32", "judge_run": "judge-run-v1", "seed": "seed-honesty-v1", "demo_script": "demo-script-v1", "rehearsal": "rehearsal-recorder-v1", "operator": "operator-runbook-v2-brain-stage",
         "submission": "submission-rehearsal-v2-brain-stage", "entry": "entry-readiness-v1", "brain_fallback": "brain-fallback-measurement-v1", "brain_chain": ["gemini", "groq"], "brain_operator": "brain-operator-stage-v1", "evidence_bundle": "evidence-bundle-v1",
        "doors": "doors-v32-coding-design-research-money-health-life", "a11y": "mobile-a11y-v1", "proof": "proof-drawer-v1", "automation": "automation-wake-v1", "brain_contract": "brain-seam-contract-v1", "onboarding": "onboarding_v1"}
        elif url.endswith("/api/proof"):
            d = json.loads(req.data.decode()) if req.data else {}
            body = app.proof_api(d.get("session", ""))
        elif "/api/state" in url:
            body = app.personal_state(url.split("session=")[1])
        elif url.endswith("/api/automation/wake"):
            import urllib.error as _ue
            d = json.loads(req.data.decode()) if req.data else {}
            code, body = app.automation_wake_api("", d.get("nonce", ""))
            raise _ue.HTTPError(url, code, "automation", {},
                                io.BytesIO(json.dumps(body).encode()))
        elif url.endswith("/api/chat"):
            self.chats += 1
            d = json.loads(req.data.decode())
            body = app.chat(d["message"], d.get("session", ""))
        else: raise AssertionError(url)
        return io.BytesIO(json.dumps(body).encode())

class LiveWalk(unittest.TestCase):
    def setUp(self):
        app.HOME_FILE = tempfile.mktemp(suffix=".json")
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
    def test_walk_passes_on_exact_build(self):
        # Health claims non-mock, so the in-process app must too, and
        # the walk now asserts connector_fresh: stub gh with fresh
        # repo data (fixture data must fail the walk, not pass it).
        old_mock, old_gh = app.MOCK, app.gh
        app.MOCK = False
        os.environ["DEVON_BUILD_SHA"] = SHA
        app._gateway = "http://stub.invalid"
        import datetime as _dt
        _now = _dt.datetime.now(_dt.timezone.utc).isoformat()
        def _gh(path):
            app._connector_fresh_at = app._stamp()
            return [
            {"full_name": "a/fresh", "language": "Python",
             "pushed_at": _now, "open_issues_count": 0,
             "stargazers_count": 5, "forks_count": 1, "private": False},
            {"full_name": "a/old", "language": "Rust",
             "pushed_at": "2020-01-01T00:00:00+00:00",
             "open_issues_count": 9, "stargazers_count": 0,
             "forks_count": 0, "private": False}]
        app.gh = _gh
        try:
            r = live_walk.run_walk("https://devon-canary-camdj.sprites.app", SHA,
                                   opener=FakeSprite(), nonce="t1")
        finally:
            app.MOCK, app.gh = old_mock, old_gh
            os.environ.pop("DEVON_BUILD_SHA", None)
            app._gateway = None; app._connector_fresh_at = ""
        self.assertEqual(r["verdict"], "pass", r["beats"])
        self.assertTrue(r["live_proven"]); self.assertEqual(len(r["receipt_sha256"]), 64)
    def test_walk_blocked_on_stale_or_prefix_stamp_no_beats(self):
        for fake in (FakeSprite(build="b" * 40), FakeSprite(build=SHA[:8], exact=False),
                     FakeSprite(mock=True)):
            r = live_walk.run_walk("https://sprite.example", SHA, opener=fake)
            self.assertEqual(r["verdict"], "blocked_build_stamp")
            self.assertFalse(r["live_proven"]); self.assertEqual(fake.chats, 0)
    def test_walk_requires_https(self):
        with self.assertRaises(ValueError):
            live_walk.run_walk("http://sprite.example", SHA, opener=FakeSprite())
    def test_walk_requires_full40(self):
        with self.assertRaises(ValueError):
            live_walk.run_walk("https://sprite.example", SHA[:8], opener=FakeSprite())
if __name__ == "__main__": unittest.main()

