import json, os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class Judge60(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
    def test_landing_first60_arc_markers(self):
        for marker in ('id="herojob"', "Finish it", "Judge first-run",
                       "resultcard", "/api/receipt", "Open artifact",
                       "Verify receipt"):
            self.assertIn(marker, app.HTML)
    def test_messy_job_artifact_receipt_verify(self):
        d = app.chat("Do my day: plan my tomorrow around deep work and rest")
        job = d["job"]; sid = d["state"]["session"]
        self.assertTrue(job["receipt"])
        self.assertTrue(job["artifact_id"])
        self.assertIn(job["artifact_id"],
                      [a["id"] for a in d["state"]["artifacts"]])
        out = app.verify_receipt_api(sid, "", job["receipt"])
        self.assertTrue(out["valid"], out)
        self.assertEqual(out["artifact_id"], job["artifact_id"])
        # another guest cannot verify / see it
        other = app.chat("hello there")["state"]["session"]
        self.assertFalse(app.verify_receipt_api(
            other, "", job["receipt"])["valid"])
        # tamper stored job -> invalid
        home = app.load_home()
        scope = [k for k, v in home["scopes"].items()
                 if any(j.get("receipt") == job["receipt"]
                        for j in v.get("jobs", []))][0]
        home["scopes"][scope]["jobs"][-1]["summary"] = "tampered"
        app.save_home(home)
        self.assertFalse(app.verify_receipt_api(
            sid, "", job["receipt"])["valid"])
    def test_judge_run_beats_from_real_state(self):
        d = app.chat("hello there")
        jr = d["state"]["judge_run"]
        self.assertEqual(jr["progress"], "0/5")
        sid = d["state"]["session"]
        app.chat("my name is Zzjudge", sid)
        app.chat("add task: try the messy job below", sid)
        d = app.chat("Do my day: plan my tomorrow around deep work", sid)
        jr = d["state"]["judge_run"]
        steps = {s["id"]: s["done"] for s in jr["steps"]}
        self.assertTrue(steps["teach"] and steps["job"] and steps["proof"]
                        and steps["task"])  # explicit add-task beat; jobs never auto-task
        self.assertEqual(jr["next_step"]["id"], "correct")

if __name__ == "__main__":
    unittest.main()
