import hashlib, os, sys, tempfile, time, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class Doors(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
    def test_research_named_unavailable_never_dressed(self):
        sid = app.chat("my name is Ada")["state"]["session"]
        r = app.chat("research is Fly pricing cheaper, show sources, "
                     "remember the answer", sid)
        self.assertEqual(r["tool"], "research.unavailable")
        self.assertIn("research_unavailable_no_source_door", r["reply"])
        d = r["state"]["doors"]["research"]
        self.assertFalse(d["available"]); self.assertEqual(d["sourced"], 0)
        self.assertEqual(r["state"]["facts"], [])
        u = app.chat("undo research", sid)
        self.assertIn("Undone: research.unavailable", u["reply"])
        self.assertEqual(u["state"]["doors"]["research"]["logged"], 0)
    def test_research_private_fact_refused_and_official_rule(self):
        sid = app.chat("i live in Lagos")["state"]["session"]
        app.chat("only official sources", sid)
        r = app.chat("research Lagos pricing show sources", sid)
        self.assertEqual(r["tool"], "research.refused-private")
        self.assertEqual(r["state"]["doors"]["research"]["logged"], 0)
        r2 = app.chat("research Fly pricing", sid)
        self.assertIn("only-official-docs rule", r2["reply"])
    def test_record_research_result_shape_and_supersede(self):
        me = app._sanitize_me(app._blank(), "guest:x")
        qh = hashlib.sha256(b"quote").hexdigest()
        self.assertIsNone(app.record_research_result(
            me, "q", [{"url": "http://x.example", "fetched_at": "t",
                       "quote_hash": qh}], "c"))
        self.assertIsNone(app.record_research_result(
            me, "q", [{"url": "https://x.example", "fetched_at": "t",
                       "quote_hash": "bad"}], "c"))
        row = app.record_research_result(
            me, "Fly pricing",
            [{"url": "https://fly.io/docs", "title": "Fly",
              "fetched_at": "2026-12-28 00:00 UTC",
              "quote_hash": qh}], "cheaper for us")
        self.assertEqual(row["status"], "sourced")
        self.assertEqual(me["facts"][0]["source"], "research")
        app.record_research_result(
            me, "Fly pricing",
            [{"url": "https://fly.io/docs", "fetched_at": "t2",
              "quote_hash": qh}], "not cheaper")
        self.assertEqual(len(me["facts"]), 1)
        self.assertIn("not cheaper", me["facts"][0]["text"])
    def test_money_deterministic_seed_excluded_floor(self):
        sid = app.chat("money balance 120000")["state"]["session"]
        app.chat("bill rent 80000 due 3rd", sid)
        app.chat("income salary 200000", sid)
        r = app.chat("can I buy the keyboard 45000 without dipping "
                     "under 50k", sid)
        self.assertEqual(r["tool"], "money.check")
        self.assertIn("Yes", r["reply"]); self.assertIn("195,000", r["reply"])
        self.assertIn("play seed excluded", r["reply"])
        self.assertEqual(r["state"]["wallet"], 2500)  # seed untouched
        app.chat("never let me go under 50000", sid)
        r2 = app.chat("can I afford keyboard 300000", sid)
        self.assertIn("Not safely", r2["reply"])
        u = app.chat("undo money", sid)
        self.assertIn("Undone: money.check", u["reply"])  # latest first
    def test_money_no_balance_never_invents(self):
        r = app.chat("can I afford keyboard 45000")
        self.assertEqual(r["tool"], "money.insufficient-data")
        self.assertIn("won't invent", r["reply"])
        self.assertIsNone(r["state"]["doors"]["money"]["current"])
    def test_health_compound_lighten_and_not_diagnosis(self):
        sid = app.chat("slept 5 hours, knee hurts, adjust today and "
                       "remind me physio Thursday")["state"]["session"]
        st = app.personal_state(sid)
        self.assertTrue(st["doors"]["health"]["lighten_today"])
        self.assertTrue(st["doors"]["health"]["tracking_not_diagnosis"])
        self.assertEqual(st["doors"]["health"]["entries"], 3)
        self.assertTrue(any("physio" in r["text"]
                            for r in st["reminders"]))
        d = app.chat("what's wrong with my knee, diagnose it", sid)
        self.assertEqual(d["tool"], "health.tracking-not-diagnosis")
        self.assertIn("don't diagnose", d["reply"])
        u = app.chat("undo health", sid)
        self.assertIn("Undone: health.appointment", u["reply"])
    def test_life_due_reminder_fires_only_on_wake(self):
        sid = app.chat("remind me to call mum tomorrow")["state"]["session"]
        st = app.personal_state(sid)
        rem = st["reminders"][0]
        self.assertTrue(rem["due_at"]); self.assertEqual(rem["surfaced_at"], 0)
        # force due, board alone must not fire it
        home = app.load_home()
        scope = [k for k in home["scopes"] if k.startswith("guest:")][0]
        home["scopes"][scope]["reminders"][0]["due_at"] = int(time.time()) - 60
        app.save_home(home)
        st = app.personal_state(sid)
        self.assertEqual(st["reminders"][0]["surfaced_at"], 0)
        self.assertEqual(len(st["doors"]["life"]["due_reminders"]), 1)
        w = app.chat("run my morning now", sid)
        self.assertIn("Due surfaced now: call mum", w["reply"])
        self.assertTrue(w["state"]["reminders"][0]["surfaced_at"])
    def test_life_plan_conflicts_and_undo(self):
        sid = app.chat("add task: gym session")["state"]["session"]
        app.chat("add task: ship fix", sid)
        app.chat("slept 4 hours", sid)
        r = app.chat("plan my day", sid)
        self.assertEqual(r["tool"], "life.plan")
        self.assertIn("lighten", r["reply"])
        self.assertEqual(r["state"]["tasks"][0]["text"], "ship fix")
        u = app.chat("undo plan", sid)
        self.assertIn("Undone: life.plan", u["reply"])
        self.assertEqual(u["state"]["tasks"][0]["text"], "gym session")
    def test_forget_everything_purges_doors_and_isolation(self):
        sid = app.chat("money balance 90000")["state"]["session"]
        app.chat("slept 5 hours", sid)
        app.chat("research Fly pricing", sid)
        other = app.chat("my money")
        self.assertIsNone(other["state"]["doors"]["money"]["current"])
        f = app.chat("forget everything about me", sid)
        d = f["state"]["doors"]
        self.assertEqual(d["money"]["entries"], 0)
        self.assertEqual(d["health"]["entries"], 0)
        self.assertEqual(d["research"]["logged"], 0)
        self.assertEqual(d["money"]["floor"], 0)
    def test_junk_door_state_sanitized_and_proof_judge(self):
        home = {"scopes": {"guest:junk": {
            "money": [{"kind": "balance", "label": "x", "amount": "lots"},
                      {"kind": "balance", "label": "ok", "amount": 7000,
                       "id": "abcd1234"}],
            "health": [{"kind": "diagnosis", "text": "bad"},
                       {"kind": "sleep", "text": "slept 9 hours",
                        "value": 9, "id": "abcd5678"}],
            "research": [{"query": "q", "status": "sourced",
                          "sources": []}]}}}
        with open(app.HOME_FILE, "w") as f:
            import json; json.dump(home, f)
        me = app._sanitize_me(home["scopes"]["guest:junk"], "guest:junk")
        self.assertEqual(len(me["money"]), 1)
        self.assertEqual(len(me["health"]), 1)
        self.assertEqual(me["research"], [])
        st = app.personal_state()
        self.assertEqual(st["proof"]["doors"]["version"],
                         "doors-v1-research-money-health-life")
        self.assertIn("research_source_door_not_granted",
                      st["proof"]["doors"]["blockers"])
        self.assertNotIn("research_source_door_not_granted",
                         st["proof"]["blockers"])  # not demo blocker
        self.assertEqual(st["judge_run"]["doors"]["research_status"],
                         "research_unavailable_no_source_door")
    def test_health_version_v15_doors(self):
        src = open(os.path.join(os.path.dirname(
            os.path.dirname(os.path.abspath(__file__))), "app.py")).read()
        self.assertIn('"day": "today-board-v15-doors-evidence"', src)
        self.assertIn('"doors-v1-research-money-health-life"', src)

if __name__ == "__main__":
    unittest.main()

class DoorsBreaker(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
    def seq(self, msgs):
        sid = None; out = []
        for m in msgs:
            r = app.chat(m, sid); sid = r["state"]["session"]
            out.append(r)
        return out
    def test_ledger_restatement_future_paid_correction(self):
        r = self.seq(["money balance 120000", "income salary 200000",
                      "money balance 320000", "my money"])
        self.assertIn("current 320000", r[-1]["reply"])
        r = self.seq(["money balance 60000",
                      "income salary 200000 due friday",
                      "can I afford keyboard 100000"])
        self.assertIn("Not safely", r[-1]["reply"])
        self.assertIn("upcoming income", r[-1]["reply"])
        r = self.seq(["money balance 100000", "bill rent 50000 due 3rd",
                      "expense rent 50000", "my money"])
        self.assertIn("bills due 0", r[-1]["reply"])
        r = self.seq(["bill rent 80000 due 3rd", "no — rent is the 5th",
                      "my money"])
        self.assertIn("due 5", r[1]["reply"])
    def test_amounts_zero_secret_floor_words(self):
        r = self.seq(["expense 2 coffees 5000"])
        self.assertIn("coffees 5,000", r[-1]["reply"])
        r = self.seq(["money balance 0", "my balance"])
        self.assertIn("current 0", r[-1]["reply"])
        r = self.seq(["bill account 0123456789 80000"])
        self.assertEqual(r[-1]["tool"], "memory.refused-secret")
        r = self.seq(["never let me go under fifty thousand",
                      "money balance 90000",
                      "can I afford keyboard 60000"])
        self.assertIn("Not safely", r[-1]["reply"])
    def test_undo_floor_check_explicit_forget_doors(self):
        r = self.seq(["money balance 120000", "money floor 50000",
                      "undo money", "my money"])
        self.assertIn("Undone: money.floor", r[2]["reply"])
        self.assertIn("floor 0", r[-1]["reply"])
        r = self.seq(["income salary 200000", "bill rent 80000 due 3rd",
                      "undo money rent", "my money"])
        self.assertIn("Undone: money.bill", r[2]["reply"])
        r = self.seq(["money balance 90000", "forget my money",
                      "my money"])
        self.assertIn("current None", r[-1]["reply"])
        r = self.seq(["research Fly pricing and forget everything"])
        self.assertEqual(r[-1]["tool"],
                         "memory.forget-compound-refused")
    def test_research_private_tokens_and_hijacks(self):
        r = self.seq(["my name is Adaeze Okafor",
                      "i live in Lagos, Nigeria",
                      "research Adaeze Lagos pricing"])
        self.assertEqual(r[-1]["tool"], "research.refused-private")
        r = self.seq(["look up my repos"])
        self.assertEqual(r[-1]["tool"], "github.repos")
        r = self.seq(["never research without asking",
                      "research Fly pricing"])
        self.assertEqual(r[-1]["tool"], "rules.blocked")
    def test_health_life_routing(self):
        r = self.seq(["add task: workout tomorrow", "my tasks"])
        self.assertIn("workout tomorrow", r[-1]["reply"])
        r = self.seq(["no headache today", "my health"])
        self.assertIn("nothing logged", r[-1]["reply"])
        r = self.seq(["do I have flu"])
        self.assertEqual(r[-1]["tool"],
                         "health.tracking-not-diagnosis")
        r = self.seq(["add task: gym session", "add task: ship fix",
                      "tomorrow's packed, move gym, remind me rent, "
                      "what's my one next move"])
        self.assertIn("next move: Do: ship fix", r[-1]["reply"])
        r = self.seq(["remind me to call mum tomorrow at 5pm"])
        self.assertIn("tomorrow 17:00", r[-1]["reply"])
    def test_rule_guard_doors_and_junk_sanitize(self):
        r = self.seq(["never buy without asking",
                      "money balance 90000",
                      "can I buy keyboard 45000"])
        self.assertEqual(r[-1]["tool"], "rules.blocked")
        me = app._sanitize_me({"research": [{
            "query": "q", "status": "sourced", "sources": [{
                "url": "https://x.example", "fetched_at": "",
                "quote_hash": "bad"}]}],
            "health": [{"kind": "sleep", "text": "slept",
                        "value": 100000, "unit": "token=abc"}],
            "money": [{"kind": "bill", "label": "rent",
                       "amount": 5, "due_label": "token=abc"}]},
            "guest:x")
        self.assertEqual(me["research"], [])
        self.assertEqual(me["health"][0]["value"], 0)
        self.assertEqual(me["health"][0]["unit"], "")
        self.assertEqual(me["money"][0]["due_label"], "")
