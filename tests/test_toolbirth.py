import json, os, shutil, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class ToolBirth(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        shutil.rmtree(os.path.join(os.path.dirname(
            os.path.abspath(app.HOME_FILE)), "devon_tools"),
            ignore_errors=True)
    def test_birth_run_undo_delete_cycle(self):
        r = app.chat("birth a tool that flags stale repos")
        sid = r["state"]["session"]
        self.assertEqual(r["tool"], "tool.birth")
        self.assertIn("own test PASS", r["reply"])
        self.assertIn("mock_fixture", r["reply"])  # named, never dressed
        self.assertIn("[MOCK]", r["reply"])
        tools = r["state"]["tools"]
        self.assertEqual([t["slug"] for t in tools], ["repo_health_30d"])
        self.assertEqual(r["state"]["today"]["tools"][0]["slug"],
                         "repo_health_30d")
        strip = r["state"]["receipts"]
        self.assertEqual(strip[-1]["action"], "tool.birth")
        self.assertTrue(strip[-1]["undoable"])
        run = app.chat("run tool repo_health_30d", sid)
        self.assertEqual(run["tool"], "tool.run")
        self.assertIn("Ran repo_health_30d", run["reply"])
        self.assertEqual(run["state"]["tools"][0]["uses"], 2)
        undo = app.chat("undo tool", sid)
        self.assertIn("Undone: tool.birth", undo["reply"])
        self.assertEqual(undo["state"]["tools"], [])
        self.assertIn("No born tool",
                      app.chat("run tool repo_health_30d", sid)["reply"])
    def test_guest_isolation_and_ship_refused(self):
        a = app.chat("birth a tool that flags stale repos")
        b = app.chat("my tools")
        self.assertEqual(b["state"]["tools"], [])
        self.assertNotIn("repo_health_30d", b["reply"])
        ship = app.chat("birth a tool that flags stale repos and ship a PR",
                        a["state"]["session"])
        self.assertEqual(ship["tool"], "devon.birth.refused-guest-ship")
        self.assertIn("Ship refused", ship["reply"])
        self.assertEqual(len(ship["state"]["tools"]), 1)
    def test_delete_and_forget_everything_purge_files(self):
        r = app.chat("birth a language census tool")
        sid = r["state"]["session"]
        scope = app.scope_of(sid, "")[0]
        code_path, test_path, catalog = app._tool_files(
            scope, "language_census")
        self.assertTrue(os.path.exists(code_path))
        self.assertTrue(os.path.exists(catalog))
        d = app.chat("delete tool language_census", sid)
        self.assertIn("Deleted language_census", d["reply"])
        self.assertFalse(os.path.exists(code_path))
        app.chat("birth a language census tool", sid)
        f = app.chat("forget everything about me", sid)
        self.assertEqual(f["state"]["tools"], [])
        self.assertFalse(os.path.exists(code_path))
        self.assertNotIn("language_census", json.dumps(f["state"]))
    def test_secret_and_unsupported_refused(self):
        r = app.chat("birth a tool that flags stale repos, "
                     "api_key = hunter2secret")
        self.assertEqual(r["tool"], "memory.refused-secret")
        self.assertNotIn("hunter2secret", r["reply"] + json.dumps(r["state"]))
        self.assertEqual(r["state"]["tools"], [])
        u = app.chat("birth a tool that teleports sandwiches")
        self.assertEqual(u["tool"], "tool.birth.refused")
        self.assertIn("held-out birth refused", u["reply"])
    def test_tampered_disk_code_refused(self):
        r = app.chat("birth a tool that flags stale repos")
        sid = r["state"]["session"]
        scope = app.scope_of(sid, "")[0]
        code_path, _, _ = app._tool_files(scope, "repo_health_30d")
        with open(code_path, "a") as f: f.write("\n# tamper\n")
        run = app.chat("run tool repo_health_30d", sid)
        self.assertIn("does not match its birth hash", run["reply"])
    def test_duplicate_birth_reruns_not_duplicates(self):
        r = app.chat("birth a tool that flags stale repos")
        sid = r["state"]["session"]
        again = app.chat("birth a tool that flags stale repos", sid)
        self.assertIn("Already born", again["reply"])
        self.assertEqual(len(again["state"]["tools"]), 1)
    def test_bare_run_slug_and_rule_guard(self):
        r = app.chat("birth a tool that flags stale repos")
        sid = r["state"]["session"]
        self.assertIn("Ran repo_health_30d",
                      app.chat("run repo_health_30d", sid)["reply"])
        app.chat("never build a tool", sid)
        self.assertEqual(
            app.chat("birth a language census tool", sid)["tool"],
            "rules.blocked")
    def test_ui_and_health_markers(self):
        self.assertIn("Born tools", app.HTML)
        self.assertIn("birth a tool that flags stale repos", app.HTML)

class BreakerToolBirth(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        shutil.rmtree(os.path.join(os.path.dirname(
            os.path.abspath(app.HOME_FILE)), "devon_tools"),
            ignore_errors=True)
    def test_secret_shapes_refused_no_leak(self):
        for msg in ("birth a tool that flags stale repos secret hunter2xyz",
                    "birth a tool that flags stale repos api key hunter2xyz",
                    "birth a tool that flags stale repos Bearer abcdefghijklmnop",
                    "birth a tool that flags stale repos github_pat_11ABCDEFG0xyz"):
            r = app.chat(msg)
            self.assertEqual(r["tool"], "memory.refused-secret", msg)
            self.assertEqual(r["state"]["tools"], [])
            self.assertNotIn("hunter2xyz", r["reply"] + json.dumps(r["state"]))
    def test_undo_exact_target_and_kind(self):
        r = app.chat("birth a tool that flags stale repos")
        sid = r["state"]["session"]
        u = app.chat("undo tool repo_health_90d", sid)
        self.assertIn("Nothing undoable", u["reply"])
        self.assertEqual(len(u["state"]["tools"]), 1)
        app.chat("add task: keepme", sid)
        u2 = app.chat("undo birth repo_health_30d", sid)
        self.assertIn("Undone: tool.birth", u2["reply"])
        self.assertEqual(u2["state"]["tools"], [])
        self.assertEqual(len(u2["state"]["tasks"]), 1)
    def test_rule_guard_verbs_and_run_and_confirm_bound(self):
        sid = app.chat("never birth tools without asking")["state"]["session"]
        self.assertEqual(app.chat(
            "invent a tool that flags stale repos 90 days", sid)["tool"],
            "rules.blocked")
        self.assertEqual(app.chat(
            "confirm ship birth a tool that flags stale repos", sid)["tool"],
            "rules.blocked")
        r = app.chat("birth a tool that flags stale repos")
        sid2 = r["state"]["session"]
        app.chat("never run my tools without asking", sid2)
        self.assertEqual(app.chat("run tool repo_health_30d", sid2)["tool"],
                         "rules.blocked")
    def test_forget_my_tool_and_dir_purge(self):
        r = app.chat("birth a tool that flags stale repos")
        sid = r["state"]["session"]
        scope = app.scope_of(sid, "")[0]
        d = app._tools_dir(scope)
        self.assertTrue(os.path.isdir(d))
        f = app.chat("forget my tool repo_health_30d", sid)
        self.assertEqual(f["state"]["tools"], [])
        app.chat("birth a tool that flags stale repos", sid)
        app.chat("forget everything about me", sid)
        self.assertFalse(os.path.exists(d))
    def test_plan_traps_and_slug_suffix(self):
        self.assertEqual(app.birth_plan("birth stale_issues tool")[0],
                         "stale_issues")
        self.assertEqual(app.birth_plan(
            "birth a tool that flags stale repos 1000 days")[1],
            "repo_health_365d")
        with self.assertRaises(ValueError):
            app.birth_plan("birth a tool that flags stale repos 30.5 days")
        r = app.chat("create repo_health_30d")
        sid = r["state"]["session"]
        self.assertEqual(r["tool"], "tool.birth")
        bad = app.chat("run tool repo_health_30d.py", sid)
        self.assertIn("Invalid tool name", bad["reply"])
        self.assertIn("Ran repo_health_30d",
                      app.chat("run tool repo_health", sid)["reply"])
    def test_junk_registry_not_proven(self):
        r = app.chat("hi"); sid = r["state"]["session"]
        home = app.load_home(); scope = list(home["scopes"])[0]
        home["scopes"][scope]["tools"] = [{
            "slug": "repo_health_30d", "kind": "repo_health", "stale": 30,
            "code_sha256": "0" * 64, "test": "PASS",
            "born": "api_key=hunter2xyz" + "x" * 5000,
            "data_source": "connector_fresh"}]
        app.save_home(home)
        st = app.personal_state(sid)
        self.assertEqual(st["tools"][0]["test"], "")
        self.assertNotIn("hunter2xyz", json.dumps(st))
        self.assertIn("unsigned",
                      app.chat("run tool repo_health_30d", sid)["reply"])
if __name__ == "__main__":
    unittest.main()
