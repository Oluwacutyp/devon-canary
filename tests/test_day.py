import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class Day(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
    def test_today_board_next_move_from_real_state(self):
        sid = app.chat("my name is Ada")["state"]["session"]
        r = app.chat("add task: ship the fix", sid)
        td = r["state"]["today"]
        self.assertEqual(td["next_move"]["kind"], "task")
        self.assertIn("ship the fix", td["next_move"]["text"])
        self.assertEqual(td["open_task_count"], 1)
        self.assertFalse(td["connector"]["fresh_call_proven"])
        self.assertIn("fallback", td["brain"]["mode"])  # never dressed
        self.assertEqual(td["proactive"]["mode"], "automation_endpoint")
        self.assertIn("not yet automation-woken", td["proactive"]["honest"])
    def test_receipt_strip_and_undo(self):
        sid = app.chat("add task: alpha")["state"]["session"]
        r = app.chat("remind me to call mum", sid)
        strip = r["state"]["receipts"]
        self.assertEqual([x["action"] for x in strip],
                         ["task.add", "reminder.add"])
        self.assertTrue(all(x["undoable"] for x in strip))
        u = app.chat("undo", sid)
        self.assertIn("Undone: reminder.add", u["reply"])
        self.assertEqual(u["state"]["reminders"], [])
        u2 = app.chat("undo", sid)
        self.assertIn("Undone: task.add", u2["reply"])
        self.assertEqual(u2["state"]["tasks"], [])
        self.assertIn("Nothing undoable", app.chat("undo", sid)["reply"])
    def test_done_undo_reopens(self):
        sid = app.chat("add task: beta")["state"]["session"]
        app.chat("done 1", sid)
        u = app.chat("undo", sid)
        self.assertFalse(u["state"]["tasks"][0]["done"])
    def test_correction_and_standing_rule_obeyed_next_ask(self):
        sid = app.chat("remember that rent is the 1st")["state"]["session"]
        c = app.chat("no — rent is the 3rd, and never comment without asking", sid)
        self.assertEqual(c["tool"], "memory.correct")
        self.assertIn("rent is 3rd", c["reply"])
        facts = c["state"]["facts"]
        self.assertTrue(any("rent is 3rd" in f for f in facts))
        self.assertFalse(any("rent is the 1st" in f for f in facts))
        self.assertEqual(len(c["state"]["rules"]), 1)
        blocked = app.chat("comment on that issue please", sid)
        self.assertEqual(blocked["tool"], "rules.blocked")
        self.assertIn("standing rule", blocked["reply"])
        other = app.chat("comment on that issue please")
        self.assertNotEqual(other["tool"], "rules.blocked")  # per-user
    def test_rule_variants_and_confirm_override(self):
        sid = app.chat("never spend on slots")["state"]["session"]
        self.assertEqual(app.chat("slots 100", sid)["tool"], "rules.blocked")
        ok = app.chat("confirm slots 100", sid)
        self.assertEqual(ok["tool"], "game.slots")
        rules = app.chat("my rules", sid)
        self.assertIn("never spend", rules["reply"])
    def test_proactive_wake_real_state_changed(self):
        sid = app.chat("my name is Ada")["state"]["session"]
        app.chat("add task: gamma", sid)
        w = app.chat("run my morning now", sid)
        self.assertEqual(w["tool"], "proactive.wake")
        self.assertIn("Next move: Do: gamma", w["reply"])
        self.assertIn("Changed since last wake", w["reply"])
        td = w["state"]["today"]
        self.assertEqual(td["proactive"]["wakes"], 1)
        self.assertTrue(td["proactive"]["last_wake"])
        w2 = app.chat("run my morning now", sid)
        self.assertIn("Nothing changed", w2["reply"])
    def test_forget_everything_purges_rules_receipts(self):
        sid = app.chat("never comment without asking")["state"]["session"]
        app.chat("add task: delta", sid)
        f = app.chat("forget everything about me", sid)
        self.assertEqual(f["state"]["rules"], [])
        # only the signed purge tombstone remains, no purged detail
        self.assertEqual([r["action"] for r in f["state"]["receipts"]],
                         ["memory.purge"])
        self.assertNotIn("delta", str(f["state"]["receipts"]))
        self.assertTrue(f["state"]["proof"]["receipts"]["chain_valid"])
        self.assertEqual(f["state"]["today"]["proactive"]["wakes"], 0)
    def test_ui_day_surface_markers(self):
        for marker in ("I do your day", "Today board", "Receipt strip",
                       "run my morning now", "never comment without asking"):
            self.assertIn(marker, app.HTML)
if __name__ == "__main__":
    unittest.main()

class BreakerDay(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
    def test_guest_cannot_birth_ship(self):
        # Ship/PR through owner connector stays owner-only; own-disk
        # birth into the guest's own scope is the tool-birth beat.
        r = app.chat("build a language census tool and ship a PR")
        self.assertEqual(r["tool"], "devon.birth.refused-guest-ship")
        # compound composes: born own-disk, ship refused by name
        self.assertEqual([t["slug"] for t in r["state"]["tools"]],
                         ["language_census"])
        self.assertIn("Ship refused", r["reply"])
    def test_rule_bypass_slots100_and_paraphrase(self):
        sid = app.chat("never spend on slots")["state"]["session"]
        self.assertEqual(app.chat("slots100", sid)["tool"], "rules.blocked")
        sid2 = app.chat("don't comment without asking")["state"]["session"]
        self.assertEqual(app.chat("reply on that issue", sid2)["tool"],
                         "rules.blocked")
        self.assertNotEqual(app.chat("never mind")["tool"], "rules.set")
        sid3 = app.chat("always comment without asking")["state"]["session"]
        self.assertNotEqual(app.chat("comment on that issue", sid3)["tool"],
                            "rules.blocked")
    def test_rule_self_trap_and_confirm_bound(self):
        sid = app.chat("never forget anything")["state"]["session"]
        app.chat("add task: keepme", sid)
        self.assertEqual(app.chat("undo", sid)["tool"], "rules.blocked")
        self.assertEqual(app.chat("confirm comment forget everything about me",
                                  sid)["tool"], "rules.blocked")
        sid2 = app.chat("never comment without asking")["state"]["session"]
        self.assertIn("never comment", app.chat("my rules", sid2)["reply"])
        self.assertIn("Rule removed",
                      app.chat("forget my rule comment", sid2)["reply"])
    def test_forget_purges_receipts_rules(self):
        sid = app.chat("my name is Ada")["state"]["session"]
        app.chat("add task: call Ada", sid)
        app.chat("never comment about Ada", sid)
        app.chat("forget my name", sid)
        st = app.personal_state(sid)
        self.assertNotIn("Ada", str(st["today"]) + str(st["receipts"])
                         + str(st["rules"]) + str(st["tasks"]))
        sid2 = app.chat("i live in Lagos")["state"]["session"]
        app.chat("forget Lagos", sid2)
        self.assertNotIn("city", app.personal_state(sid2)["identity"])
        sid3 = app.chat("remember that parent is visiting")["state"]["session"]
        app.chat("forget rent", sid3)
        self.assertTrue(any("parent" in f for f in
                            app.personal_state(sid3)["facts"]))
    def test_undo_wrong_target_and_tamper(self):
        sid = app.chat("add task: alpha")["state"]["session"]
        app.chat("add task: alpha", sid)
        app.chat("done 1", sid); app.chat("done 2", sid)
        app.chat("undo", sid)
        tasks = app.personal_state(sid)["tasks"]
        self.assertTrue(tasks[0]["done"]); self.assertFalse(tasks[1]["done"])
        home = app.load_home(); scope = list(home["scopes"])[0]
        for r in home["scopes"][scope]["receipts"]:
            if r.get("undo"): r["undo"]["text"] = "tampered"
        app.save_home(home)
        self.assertIn("Nothing undoable", app.chat("undo", sid)["reply"])
    def test_correction_false_positives(self):
        r = app.chat("No worries she is happy")
        self.assertNotEqual(r["tool"], "memory.correct")
        sid = app.chat("my language is English")["state"]["session"]
        app.chat("no — my language is Yoruba", sid)
        self.assertEqual(app.personal_state(sid)["identity"]["language"],
                         "Yoruba")
        sid2 = app.chat("remember that my rent is the 1st")["state"]["session"]
        app.chat("no — rent is the 3rd", sid2)
        facts = app.personal_state(sid2)["facts"]
        self.assertEqual(len([f for f in facts if "rent" in f]), 1)
    def test_wake_not_hijacked_and_junk_state(self):
        sid = app.chat("add task: wake up early")["state"]["session"]
        st = app.personal_state(sid)
        self.assertEqual(st["today"]["proactive"]["wakes"], 0)
        self.assertEqual(st["tasks"][0]["text"], "wake up early")
        home = app.load_home(); scope = list(home["scopes"])[0]
        home["scopes"][scope].update(
            {"identity": "Ada", "wallet": {}, "day": {"wakes": "many"},
             "reminders": ["call mum"], "rules": ["never comment x"]})
        app.save_home(home)
        st = app.personal_state(sid)  # must not crash
        self.assertEqual(st["wallet"], 2500)
    def test_receipts_for_daily_slots_identity(self):
        sid = app.chat("my name is Ada")["state"]["session"]
        app.chat("daily", sid)
        r = app.chat("slots 100", sid)
        actions = [x["action"] for x in r["state"]["receipts"]]
        self.assertIn("identity.learn", actions)
        self.assertIn("wallet.daily", actions)
        self.assertIn("game.slots", actions)
