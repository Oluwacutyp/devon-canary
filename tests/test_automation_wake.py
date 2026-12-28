import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
KEY="cron-key-0123456789abcdef0123456789"
class Wake(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        os.environ.pop("DEVON_AUTOMATION",None); os.environ.pop("DEVON_AUTOMATION_KEY",None)
        app._auto_failures.clear()
    def tearDown(self):
        os.environ.pop("DEVON_AUTOMATION",None); os.environ.pop("DEVON_AUTOMATION_KEY",None)
    def cfg(self):
        os.environ["DEVON_AUTOMATION"]="1"; os.environ["DEVON_AUTOMATION_KEY"]=KEY
    def test_unconfigured_weak_fail_closed(self):
        self.assertEqual(app.automation_wake_api(KEY,"nonce-12345678")[0],503)
        os.environ["DEVON_AUTOMATION"]="1"; os.environ["DEVON_AUTOMATION_KEY"]="a"*32
        self.assertEqual(app.automation_wake_api("a"*32,"nonce-12345678")[0],503)
        self.assertEqual(app.automation_status()["blocker"],"proactive_automation_not_configured")
    def test_wrong_key_nonce_session(self):
        self.cfg()
        self.assertEqual(app.automation_wake_api("wrong-key-0123456789","nonce-12345678")[0],401)
        self.assertEqual(app.automation_wake_api(KEY,"x")[0],400)
        self.assertEqual(app.automation_wake_api(KEY,"nonce-12345678",session="guest")[0],403)
    def test_wake_signed_replay_rate_status(self):
        self.cfg()
        code,d=app.automation_wake_api(KEY,"cron-2026-12-28-am")
        self.assertEqual(code,200); self.assertFalse(d["replayed"])
        self.assertTrue(app._automation_receipt_ok(d["wake_receipt"]))
        self.assertTrue(d["automation"]["recorded_signed_receipt"])
        self.assertTrue(d["automation"]["fresh_within_36h"])
        self.assertIsNone(d["automation"]["blocker"])
        code2,d2=app.automation_wake_api(KEY,"cron-2026-12-28-am")
        self.assertTrue(d2["replayed"]); self.assertEqual(d2["wake_receipt_seq"],1)
        self.assertEqual(app.automation_wake_api(KEY,"cron-other-nonce1")[0],429)
        self.assertNotIn(KEY,str(d)+str(app.load_home()))
    def test_planted_unsigned_earns_nothing(self):
        self.cfg(); home=app.load_home()
        home["automation"]={"seq":99,"last_receipt":{"action":"proactive.wake","wake_at":9999999999,"seq":99,"sig":"x"}}
        app.save_home(home)
        st=app.automation_status()
        self.assertFalse(st["recorded_signed_receipt"])
        self.assertEqual(st["blocker"],"proactive_automation_not_recorded")
if __name__=="__main__": unittest.main()
