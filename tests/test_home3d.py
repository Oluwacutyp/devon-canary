import datetime, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_HOME", os.path.join(tempfile.mkdtemp(), "home.json"))
import app

NOW = datetime.datetime(2026, 12, 28, 20, 0, tzinfo=datetime.timezone.utc)
def stamp(min_ago):
    return (NOW - datetime.timedelta(minutes=min_ago)).strftime("%Y-%m-%d %H:%M UTC")
BRAIN = {"live": True, "model": "llama-test", "provider": "groq", "via": "x"}

def me(**kw):
    m = app._blank(); m.update(kw); return m

class HomeState(unittest.TestCase):
    def test_idle_sleep_honest(self):
        h = app.devon_home_state(me(), brain=BRAIN, now=NOW)
        self.assertEqual(h["mood"], "idle")
        self.assertEqual(h["avatar_state"], "sleep")
        self.assertTrue(h["derivation"])
        self.assertEqual(h["signals"]["memory_count"], 0)
        self.assertIsNone(h["current"])
    def test_busy_typing_current_task_tools(self):
        m = me(tasks=[{"text": "ship home", "done": False}],
               facts=["likes purple"],
               activity=[{"t": stamp(1), "kind": "file", "text": "uploaded x"},
                         {"t": stamp(2), "kind": "schedule", "text": "fired: ping"},
                         {"t": stamp(3), "kind": "goal", "text": "progress 1/2: run"}])
        h = app.devon_home_state(m, brain=BRAIN, now=NOW, username="alice")
        self.assertEqual(h["mood"], "busy"); self.assertEqual(h["avatar_state"], "typing")
        self.assertEqual(h["current"]["text"], "ship home")
        self.assertEqual(h["signals"]["memory_count"], 1)
        self.assertIn("file", h["signals"]["tools_running"])
        self.assertEqual(h["brain"]["model"], "llama-test")
        self.assertEqual(h["account"], "alice")
    def test_blocked_failed_job_and_brain_down(self):
        m = me(jobs=[{"goal": "build x", "status": "blocked"}],
               tasks=[{"text": "t", "done": False}])
        h = app.devon_home_state(m, brain={"live": False, "model": "m"}, now=NOW)
        self.assertEqual(h["mood"], "blocked"); self.assertEqual(h["avatar_state"], "blocked")
        self.assertTrue(any("blocked" in d for d in h["derivation"]))
    def test_celebrating_recent_complete(self):
        m = me(jobs=[{"goal": "win", "status": "complete", "finished_at": stamp(5)}])
        h = app.devon_home_state(m, brain=BRAIN, now=NOW)
        self.assertEqual(h["mood"], "celebrating"); self.assertEqual(h["avatar_state"], "celebrate")
    def test_tired_load_errors(self):
        acts = [{"t": stamp(i), "kind": "connector", "text": "call: HTTP 500 error"}
                for i in range(1, 14)]
        h = app.devon_home_state(me(activity=acts), brain=BRAIN, now=NOW)
        self.assertEqual(h["mood"], "tired"); self.assertEqual(h["avatar_state"], "sleep")
        self.assertGreaterEqual(h["signals"]["errors_recent"], 3)
    def test_rooms_real_pages_counts(self):
        m = me(facts=["a", "b"], notes=[{"text": "n"}], media=[{"kind": "image"}],
               files=[{"name": "f"}], born_tools={"tool1": {}},
               browser={"history": [{"url": "x"}], "cookies": {}, "last": None})
        h = app.devon_home_state(m, brain=BRAIN, now=NOW)
        rooms = {r["id"]: r for r in h["rooms"]}
        for rid in ("organs", "memory", "browser", "research", "media",
                    "game", "support", "settings", "developer"):
            self.assertIn(rid, rooms)
            self.assertIn(rooms[rid]["page"],
                          ("connectors", "memory", "browser", "search", "media",
                           "game", "support", "settings", "developer"))
        self.assertEqual(rooms["memory"]["count"], 3)  # 2 facts + 1 note
        self.assertEqual(rooms["browser"]["count"], 1)
        self.assertEqual(rooms["organs"]["count"], 1)
    def test_two_user_isolation_and_rev_poll(self):
        app.HOME_FILE = os.path.join(tempfile.mkdtemp(), "home.json")
        home = app.load_home()
        home.setdefault("scopes", {})["user:aaa"] = me(
            facts=["alice secret fact"], tasks=[{"text": "alice task", "done": False}])
        home["scopes"]["user:bbb"] = me(facts=["bob fact"])
        home.setdefault("accounts", {})["alice"] = {"username": "alice", "scope": "user:aaa"}
        home["accounts"]["bob"] = {"username": "bob", "scope": "user:bbb"}
        app.save_home(home)
        # drive via scope internals: personal_home takes session; use auth sessions
        import hashlib, secrets
        toks = {}
        home = app.load_home()
        for who, scope in (("alice", "user:aaa"), ("bob", "user:bbb")):
            tok = "auth." + secrets.token_urlsafe(18); toks[who] = tok
            home.setdefault("auth_sessions", {})[
                hashlib.sha256(tok.encode()).hexdigest()] = {
                "scope": scope, "exp": NOW.timestamp() + 999999999}
        app.save_home(home)
        ha = app.personal_home(toks["alice"]); hb = app.personal_home(toks["bob"])
        self.assertEqual(ha["account"], "alice"); self.assertEqual(hb["account"], "bob")
        self.assertEqual(ha["signals"]["memory_count"], 1)
        self.assertEqual(ha["current"]["text"], "alice task")
        self.assertNotIn("alice", str(hb))
        again = app.personal_home(toks["alice"], since=ha["rev"])
        self.assertTrue(again.get("unchanged"))
    def test_state_carries_home(self):
        st = app._state_of(me(facts=["x"]), "guest:testhome", False, None)
        self.assertIn("home", st)
        self.assertEqual(st["home"]["signals"]["memory_count"], 1)

class HomePage(unittest.TestCase):
    def test_single_devon_home_no_team_desks(self):
        self.assertIn("Devon Home", app.HTML)
        self.assertIn('id="page-office"', app.HTML)  # route alias kept
        self.assertIn('home:1', app.HTML)
        seg = app.HTML[app.HTML.index("// --- Devon Home"):app.HTML.index("// --- Devon Home") + 30000]
        for name in ("Vrede", "Anu", "Merlin", "striker", "OFFICE_DESKS", "officeDesk"):
            self.assertNotIn(name, seg)
        self.assertIn("HOME_ROOMS", seg)
        for room in ("Memory library", "Browser desk", "Research lab",
                     "Media studio", "Game arcade", "Support", "Settings", "Developer", "Organs"):
            self.assertIn(room, seg)
    def test_avatar_states_and_live_poll(self):
        for tok in ("homeAvatar", "typing", "thinking", "celebrate", "sleep", "blocked",
                    "/api/home", "homePoll", "showPage(r.page)", "derivation",
                    "home-mood", "home-rooms"):
            self.assertIn(tok, app.HTML)
    def test_health_marker(self):
        self.assertIn("devon-home3d", app.home_status())
        self.assertIn("devon-home3d", app.office_status())

if __name__ == "__main__":
    unittest.main()
