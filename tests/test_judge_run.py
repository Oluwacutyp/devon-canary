import json, os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ["DEVON_OWNER_KEY"] = "owner-test-key"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class JudgeRun(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        self._old_key = app.OWNER_KEY
        app.OWNER_KEY = "owner-test-key"
    def tearDown(self):
        app.OWNER_KEY = self._old_key
    def guest(self):
        d = app.chat("judge run")
        return d["state"]["session"], d
    def test_fresh_guest_zero_of_five_seed_honest(self):
        sid, d = self.guest()
        jr, seed = d["state"]["judge_run"], d["state"]["seed"]
        self.assertEqual(d["tool"], "judge.run")
        self.assertEqual(jr["progress"], "0/5")
        self.assertEqual(jr["scope"], "guest")
        self.assertFalse(seed["data_seeded"])
        self.assertTrue(seed["wallet_untouched_seed"])
        self.assertEqual(seed["seeded"][0]["amount"], 2500)
        self.assertFalse(seed["seeded"][0]["earned"])
        self.assertIn("nothing seeded but 2500", d["reply"])
        st = app.personal_state(sid)
        self.assertEqual(st["judge_run"]["next_step"]["id"], "teach")
    def test_beats_earn_from_real_state_only(self):
        sid, _ = self.guest()
        app.chat("my name is Zzjudge", sid)
        app.chat("add task: ship it", sid)
        d = app.chat("judge run", sid)
        self.assertEqual(d["state"]["judge_run"]["progress"], "2/5")  # task alone does not earn morning
        app.chat("run my morning now", sid)
        d = app.chat("judge run", sid)
        steps = {s["id"]: s["done"]
                 for s in d["state"]["judge_run"]["steps"]}
        self.assertTrue(steps["teach"] and steps["task"]
                        and steps["morning"])
        self.assertFalse(steps["proof"])  # proof needs a receipted job
        self.assertFalse(steps["correct"])
    def test_reset_confirm_gated_then_purges_guest_only(self):
        sid, _ = self.guest()
        app.chat("my name is Zzjudge", sid)
        app.chat("add task: secret-task-xyz", sid)
        app.chat("daily", sid)
        other = app.chat("my name is Other")["state"]["session"]
        ask = app.chat("reset my demo", sid)
        self.assertEqual(ask["tool"], "demo.reset.confirm-required")
        self.assertIn("secret-task-xyz",
                      json.dumps(app.personal_state(sid)))
        done = app.chat("reset my demo confirm", sid)
        self.assertEqual(done["tool"], "demo.reset")
        st = app.personal_state(sid)
        self.assertNotIn("Zzjudge", json.dumps(st))
        self.assertNotIn("secret-task-xyz", json.dumps(st))
        self.assertEqual(st["wallet"], 2500)
        self.assertEqual(st["judge_run"]["progress"], "0/5")
        self.assertEqual(app.personal_state(other)["identity"]["name"],
                         "Other")
    def test_reset_api_owner_refused_and_confirm_required(self):
        sid, _ = self.guest()
        app.chat("add task: keepme", sid)
        code, out = app.demo_reset_api(sid, "", "")
        self.assertEqual(code, 400)
        self.assertIn("keepme", json.dumps(app.personal_state(sid)))
        code, out = app.demo_reset_api(sid, "owner-test-key",
                                       "reset-my-demo")
        self.assertEqual(code, 403)
        self.assertEqual(out["error"], "demo_reset_guest_only")
        code, out = app.demo_reset_api(sid, "", "reset-my-demo")
        self.assertEqual(code, 200)
        self.assertNotIn("keepme", json.dumps(app.personal_state(sid)))
    def test_owner_chat_reset_refused(self):
        d = app.chat("reset my demo confirm", "",
                     owner_key="owner-test-key")
        self.assertEqual(d["tool"], "demo.reset.refused-owner")
    def test_pre_reset_op_retry_does_not_resurrect(self):
        sid, _ = self.guest()
        app.chat("add task: resurrect-me", sid, op_id="op-judge-1234")
        app.chat("reset my demo", sid)
        app.chat("reset my demo confirm", sid)
        d = app.chat("add task: resurrect-me", sid,
                     op_id="op-judge-1234")
        self.assertIn("purged by demo reset", d["reply"])
        self.assertEqual(app.personal_state(sid)["tasks"], [])
    def test_ui_and_health_markers(self):
        self.assertIn("Judge first-run", app.HTML)
        self.assertIn("?demo=1", app.HTML)
        self.assertIn("seeded play credits", app.HTML)
        self.assertIn("today-board-v47-doors32", open(
            os.path.join(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))), "app.py")).read())

    def test_confirm_without_ask_no_mutation_and_daily_kept(self):
        sid, _ = self.guest()
        app.chat("add task: keepme", sid)
        d = app.chat("reset my demo confirm", sid)
        self.assertEqual(d["tool"], "demo.reset.confirm-required")
        self.assertIn("keepme", json.dumps(app.personal_state(sid)))
        d0 = app.chat("daily", sid)  # owner 09:08: quests, not flat claim
        self.assertIn("quest", d0["reply"].lower())
        self.assertEqual(app.personal_state(sid)["wallet"], 2500)
        app.chat("reset my demo", sid)
        app.chat("reset my demo confirm", sid)
        st = app.personal_state(sid)
        self.assertEqual(st["wallet"], 2500)
        self.assertTrue(st["seed"]["wallet_untouched_seed"])  # quests viewed, wallet never touched
        d = app.chat("claim quests", sid)
        self.assertIn("Nothing to claim", d["reply"])  # reset cannot farm quests
    def test_reset_api_no_session_creates_nothing(self):
        code, out = app.demo_reset_api("", "", "reset-my-demo")
        self.assertEqual(code, 400)
        self.assertEqual(out["error"], "demo_reset_session_required")
    def test_never_delete_rule_blocks_reset(self):
        sid, _ = self.guest()
        app.chat("never delete anything", sid)
        d = app.chat("reset my demo", sid)
        self.assertEqual(d["tool"], "rules.blocked")
    def test_planted_junk_earns_no_beats(self):
        me = app._blank()
        me["identity"] = {"name": "Planted"}
        me["tasks"] = [{"text": "planted", "done": False}]
        me["fact_history"] = [{"field": "city", "was": "a", "now": "b"}]
        me["day"] = {"wakes": 99, "last_wake": "", "snapshot": {}}
        jr = app._judge_run(app._sanitize_me(me, "guest:x"), False)
        self.assertEqual(jr["progress"], "0/5")
    def test_demo_mode_ui_suppresses_owner_key(self):
        self.assertIn("devon-demo", app.HTML)
        self.assertIn("owner key ignored (not deleted)", app.HTML)
        self.assertIn("orphaned, not purged", app.HTML)

if __name__ == "__main__":
    unittest.main()
