import os, sys, tempfile, time, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
KEY="cron-key-0123456789abcdef0123456789"
class Honesty(unittest.TestCase):
    def setUp(self):
        for p in (app.HOME_FILE, app.HOME_FILE+".bak"):
            if os.path.exists(p): os.remove(p)
        self._mock, self._gw = app.MOCK, app._gateway
        self._env = {k: os.environ.get(k) for k in
                     ("GITHUB_GATEWAY","DEVON_AUTOMATION","DEVON_AUTOMATION_KEY")}
        for k in self._env: os.environ.pop(k, None)
        app.MOCK=False; app._gateway=None; app._connector_reset()
        app._auto_failures.clear()
    def tearDown(self):
        app.MOCK, app._gateway = self._mock, self._gw; app._connector_reset()
        for k,v in self._env.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k]=v
    def test_not_discovered_honest(self):
        self.assertEqual(app.connector_status(), "not-yet-discovered")
        st=app.connector_proof_status()
        self.assertFalse(st["fresh"]); self.assertFalse(st["recorded_signed_receipt"])
        self.assertEqual(st["blocker"], "github_connector_not_yet_discovered")
        name, ready, errs = app._connector_operator()
        self.assertEqual((name, ready), ("not-yet-discovered", False))
    def test_env_gateway_alone_not_ready(self):
        os.environ["GITHUB_GATEWAY"]="https://gateway.example.com/github"
        self.assertEqual(app.connector_status(), "gateway-stale-unproven")
        name, ready, errs = app._connector_operator()
        self.assertFalse(ready); self.assertIn("stale-unproven", name)
        self.assertEqual(errs, ["github_connector_not_fresh_proven"])
    def test_forged_and_stale_receipt_earn_nothing(self):
        home=app.load_home()
        home["connector_github"]={"seq":9,"last_receipt":{
            "action":"connector.github.ok","at":int(time.time()),
            "method":"GET","path_hash":"a"*64,"seq":9,"sig":"x"}}
        app.save_home(home)
        self.assertFalse(app.connector_proof_status()["fresh"])
        core={"action":"connector.github.ok","at":int(time.time())-10000,
              "method":"GET","path_hash":app.h("/user"),"seq":10}
        home=app.load_home()
        home["connector_github"]={"seq":10,
            "last_receipt":{**core,"sig":app.sign(core)}}
        app.save_home(home)
        st=app.connector_proof_status()
        self.assertTrue(st["recorded_signed_receipt"]); self.assertFalse(st["fresh"])
        self.assertEqual(st["blocker"], "github_connector_not_fresh_proven")
    def test_real_call_records_signed_receipt_survives_restart(self):
        old_raw=app._gh_raw
        app._gh_raw=lambda path: {"login":"Oluwacutyp","public_repos":14}
        try:
            out=app.gh("/user"); self.assertEqual(out["login"], "Oluwacutyp")
        finally: app._gh_raw=old_raw
        st=app.connector_proof_status()
        self.assertTrue(st["fresh"]); self.assertTrue(st["recorded_signed_receipt"])
        self.assertNotIn("/user", str(app.load_home()["connector_github"]))
        # restart: in-memory proof and gateway gone, receipt still fresh
        app._connector_reset(); app._gateway=None
        self.assertEqual(app.connector_status(), "gateway-fresh")
        name, ready, errs = app._connector_operator()
        self.assertEqual((name, ready, errs), ("gateway-fresh", True, []))
    def test_mock_call_records_nothing(self):
        app.MOCK=True
        app.gh("/user")
        self.assertFalse(app.connector_proof_status()["recorded_signed_receipt"])
        self.assertEqual(app.connector_proof_status()["blocker"],
                         "github_connector_mock")
    def test_automation_fail_closed_first_wake_honesty(self):
        st=app.automation_status()
        self.assertFalse(st["configured"]); self.assertFalse(st["cron_recorded"])
        self.assertFalse(st["first_wake_owed"])
        self.assertEqual(app.automation_wake_api(KEY,"nonce-12345678")[0],503)
        os.environ["DEVON_AUTOMATION"]="1"; os.environ["DEVON_AUTOMATION_KEY"]="short"
        self.assertEqual(app.automation_wake_api("short","nonce-12345678")[0],503)
        os.environ["DEVON_AUTOMATION_KEY"]=KEY
        st=app.automation_status()
        self.assertTrue(st["configured"]); self.assertTrue(st["first_wake_owed"])
        self.assertFalse(st["cron_recorded"])
        self.assertEqual(st["blocker"], "proactive_automation_not_recorded")
        code,d=app.automation_wake_api(KEY,"cron-first-wake-01")
        self.assertEqual(code,200)
        st=app.automation_status()
        self.assertTrue(st["cron_recorded"]); self.assertFalse(st["first_wake_owed"])
        self.assertIsNone(st["blocker"])
        code2,d2=app.automation_wake_api(KEY,"cron-first-wake-01")
        self.assertTrue(d2["replayed"])
        self.assertEqual(d2["wake_receipt_seq"], d["wake_receipt_seq"])
        self.assertNotIn(KEY, str(d)+str(st)+str(app.load_home()))
if __name__=="__main__": unittest.main()
