import base64, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app

class Refill(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        app.brain_gateway = lambda: ""
        self.s = app.auth_action("register", "refill_user", "password123", "")["session"]
    def test_files_library_lifecycle_isolation_attach(self):
        data = base64.b64encode(b"hello devon file\nsecond line").decode()
        st = app.files_action("upload", self.s, name="notes.txt", mime="text/plain", data_b64=data)
        self.assertEqual(len(st["files"]), 1)
        fid = st["files"][0]["id"]
        self.assertNotIn("data_b64", st["files"][0])
        self.assertIn("hello devon", st["files"][0]["preview"])
        dl = app.files_action("download", self.s, file_id=fid)
        self.assertEqual(base64.b64decode(dl["data_b64"]), b"hello devon file\nsecond line")
        hits = app.search_all(self.s, query="hello devon")["hits"]
        self.assertTrue(any(h["kind"] == "file" for h in hits))
        st = app.files_action("attach", self.s, file_id=fid)
        self.assertTrue(any("notes.txt" in a["title"] for a in st["artifacts"]))
        s2 = app.auth_action("register", "refill_two", "password123", "")["session"]
        self.assertEqual(app.personal_state(s2)["files"], [])
        with self.assertRaises(ValueError):
            app.files_action("download", s2, file_id=fid)
        with self.assertRaises(ValueError):
            app.files_action("upload", self.s, name="big.bin", data_b64=base64.b64encode(b"x" * 3000000).decode())
        st = app.files_action("delete", self.s, file_id=fid)
        self.assertEqual(st["files"], [])
    def test_schedule_job_executes_artifact_push_activity(self):
        st = app.schedules_action("add", self.s, text="task: calculate 6*7 and save note", cadence="daily", at="09:00", kind="job")
        self.assertEqual(st["schedules"][0]["kind"], "job")
        home = app.load_home()
        for me in home["scopes"].values():
            for r in me.get("schedules", []): r["next_due"] = "2020-01-01 09:00"
        app.save_home(home)
        app.background_tick()
        st = app.personal_state(self.s)
        self.assertTrue(st["jobs"], "schedule job must create a job")
        self.assertTrue(st["artifacts"], "schedule job must save artifact")
        self.assertTrue(any("schedule job" in a["text"] for a in st["activity"]))
        self.assertTrue(any("finished" in n["body"].lower() or "job" in n["title"].lower() for n in st["notifications"]))
        self.assertEqual(st["schedules"][0].get("last_status"), st["jobs"][-1].get("status", "complete") if st["jobs"] else "complete")
    def test_generic_connector_vault_masked_test_executor(self):
        calls = []
        orig = app._connector_http
        def fake(url, headers):
            calls.append((url, dict(headers)))
            return 200, '{"ok":true,"value":42}'
        app._connector_http = fake
        orig_guard = app._public_url_guard
        app._public_url_guard = lambda url, resolve=True: orig_guard(url, resolve=False)
        try:
            st = app.connectors_action("add", self.s, name="myapi", base_url="https://example.com/v1",
                                       auth_header="X-Api-Key", auth_value="supersecretvalue123", test_path="/ping")
            row = st["connectors"][0]
            self.assertEqual(row["name"], "myapi")
            self.assertNotIn("supersecretvalue123", str(st))
            self.assertTrue(row["auth_masked"].endswith("e123"))
            out = app.connectors_action("test", self.s, name="myapi")
            self.assertTrue(out["ok"]); self.assertIn("42", out["detail"])
            self.assertEqual(calls[-1][1].get("X-Api-Key"), "supersecretvalue123")
            # executor tool uses it
            home = app.load_home(); me = list(home["scopes"].values())[0]
            reg = app._tool_registry(me, False)
            self.assertIn("connector.call", reg)
            self.assertIn("42", reg["connector.call"][1]({"name": "myapi", "path": "/data"}))
            self.assertIn("files.read", reg)
            with self.assertRaises(ValueError):
                app.connectors_action("add", self.s, name="bad", base_url="http://127.0.0.1/admin", auth_value="x")
            st = app.connectors_action("delete", self.s, name="myapi")
            self.assertEqual(st["connectors"], [])
        finally:
            app._connector_http = orig; app._public_url_guard = orig_guard
    def test_organs_ui_pages_present(self):
        html = app.HTML
        for page in ("files", "schedules", "goals", "calendar", "activity", "connectors"):
            self.assertIn(f'id="page-{page}"', html)
            self.assertIn(f'data-page="{page}"', html)
        for api in ("/api/files", "/api/connectors"):
            self.assertIn(api, html)
        self.assertIn("kind", html)  # schedule job toggle wired
if __name__ == "__main__":
    unittest.main()
