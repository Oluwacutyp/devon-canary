import datetime, os, unittest
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime.datetime(2026, 12, 31, 9, 0)

def home(**settings):
    me = app._blank()
    me["settings"]["proactive"] = True
    me["settings"].update(settings)
    return me

class Brief2(unittest.TestCase):
    def test_nothing_and_far_future_do_not_count(self):
        me = home()
        me["tasks"] = [
            {"text": "undated chore"},
            {"text": "later today", "due": "2026-12-31 18:00"},
            {"text": "clash A", "due": "2027-01-05 09:00"},
            {"text": "clash B", "due": "2027-01-05 09:00"},
        ]
        d = app.proactive_decision(me, now=NOW)
        self.assertFalse(d["send"]); self.assertEqual(d["reason"], "nothing_counts")
        self.assertFalse(app.frontier_brief(me, now=NOW)["interrupt"])

    def test_checkpoint_counts_with_real_next(self):
        me = home(); app.delegate_enqueue(me, "pay rent")
        d = app.proactive_decision(me, now=NOW)
        self.assertTrue(d["send"]); self.assertEqual(d["severity"], 4)
        self.assertIn("approval checkpoint: pay rent", d["body"])
        self.assertNotIn("Nothing pressing", d["body"])
        self.assertIn("Approve or reject checkpoint", d["body"])

    def test_browser_handoff_blocked_eval_invalid_count(self):
        me = home()
        row = app.delegate_enqueue(me, "research options")["row"]
        # Blocked delegate signal.
        for r in me["delegate_ledger"]:
            if r["id"] == row["id"]:
                r["state"] = "blocked"; r["reason"] = "no_executor"
        kinds = [s["kind"] for s in app.proactive_signals(me, now=NOW)]
        self.assertIn("delegate_blocked", kinds)
        # Eval regressions count at normal severity.
        me2 = home(); me2["eval_regressions"] = [{"id": "case-a", "failures": ["x"]}]
        d = app.proactive_decision(me2, now=NOW)
        self.assertTrue(d["send"]); self.assertEqual(d["severity"], 2)
        # Invalid receipt integrity via brief field.
        b = app.frontier_brief(home(), now=NOW); b["delegate_receipts_invalid"] = 2
        kinds = [s["kind"] for s in app.proactive_signals(home(), brief=b, now=NOW)]
        self.assertIn("receipt_integrity", kinds)

    def test_starting_soon_and_near_clash(self):
        me = home(); me["tasks"] = [
            {"text": "dentist", "due": "2026-12-31 09:10"},
            {"text": "call A", "due": "2026-12-31 10:00"},
            {"text": "call B", "due": "2026-12-31 10:00"},
        ]
        d = app.proactive_decision(me, now=NOW)
        self.assertTrue(d["send"])
        kinds = [s["kind"] for s in d["signals"]]
        self.assertIn("starting_soon", kinds); self.assertIn("clash", kinds)

    def test_cooldown_cap_and_escalation(self):
        me = home(); me["tasks"] = [{"text": "old", "due": "2026-12-30 12:00"}]
        d = app.proactive_decision(me, now=NOW); self.assertTrue(d["send"])
        self.assertTrue(app.proactive_record(me, d))
        # Same set: already sent. New same-severity: cooldown.
        self.assertEqual(app.proactive_decision(me, now=NOW)["reason"], "already_sent")
        me["tasks"].append({"text": "old2", "due": "2026-12-30 10:00"})
        d2 = app.proactive_decision(me, now=NOW + datetime.timedelta(minutes=5))
        self.assertFalse(d2["send"]); self.assertEqual(d2["reason"], "cooldown")
        # Escalation to checkpoint breaks cooldown.
        app.delegate_enqueue(me, "pay rent")
        d3 = app.proactive_decision(me, now=NOW + datetime.timedelta(minutes=6))
        self.assertTrue(d3["send"])
        # Daily cap blocks non-critical after cap.
        me2 = home(proactive_daily_cap=1, proactive_cooldown_hours=0)
        me2["tasks"] = [{"text": "old", "due": "2026-12-30 09:00"}]
        app.proactive_record(me2, app.proactive_decision(me2, now=NOW))
        me2["tasks"].append({"text": "old2", "due": "2026-12-30 10:00"})
        d4 = app.proactive_decision(me2, now=NOW + datetime.timedelta(hours=1))
        self.assertFalse(d4["send"]); self.assertEqual(d4["reason"], "daily_cap")

    def test_quiet_snooze_off_authority(self):
        me = home(proactive_quiet_start="08:00", proactive_quiet_end="10:00")
        me["tasks"] = [{"text": "old", "due": "2026-12-30 09:00"}]
        self.assertEqual(app.proactive_decision(me, now=NOW)["reason"], "quiet_hours")
        me = home(proactive_snooze_until="2026-12-31 12:00")
        me["tasks"] = [{"text": "old", "due": "2026-12-30 12:00"}]
        d = app.proactive_decision(me, now=NOW)
        self.assertEqual(d["reason"], "snoozed"); self.assertEqual(d["retry_at"], "2026-12-31 12:00")
        me["settings"]["proactive"] = False
        self.assertEqual(app.proactive_decision(me, now=NOW)["reason"], "proactive_off")
        me = home(authority="observe")
        me["tasks"] = [{"text": "old", "due": "2026-12-30 09:00"}]
        self.assertEqual(app.proactive_decision(me, now=NOW)["reason"], "authority_observe_only")

    def test_forged_state_sanitised_and_import_dropped(self):
        me = home()
        me["proactive_state"] = {"day": "2026-12-31", "count": 999,
            "last_sent": "2999-01-01 09:00", "last_severity": 99,
            "last_fingerprint": "not-hex", "last_signal_keys": ["x", "a"*16]}
        me["settings"]["proactive_snooze_until"] = "2999-01-01 09:00"
        out = app._sanitize_me(me)
        self.assertEqual(out["proactive_state"]["count"], 100)
        self.assertEqual(out["proactive_state"]["last_sent"], "")
        self.assertEqual(out["proactive_state"]["last_severity"], 5)
        self.assertLessEqual(out["settings"]["proactive_snooze_until"], "2027-01-08 23:59")
        cleaned = app._import_clean({"proactive_state": {"count": 9},
            "settings": {"proactive": True, "proactive_daily_cap": 1, "theme": "aurora"}})
        self.assertNotIn("proactive_state", cleaned)
        self.assertNotIn("proactive_daily_cap", cleaned["settings"])

    def test_chat_status_snooze_quiet_and_brief(self):
        me = home(); me["tasks"] = [{"text": "old", "due": "2026-12-30 09:00"}]
        out, tool = app.delegate_chat(me, "proactive status", "proactive status")
        self.assertEqual(tool, "frontier.brief"); self.assertIn("Counting now", out)
        out, _ = app.delegate_chat(me, "snooze proactive 4h", "snooze proactive 4h")
        self.assertIn("snoozed until", out)
        self.assertTrue(me["settings"]["proactive_snooze_until"])
        out, _ = app.delegate_chat(me, "resume proactive", "resume proactive")
        self.assertIn("resumed", out); self.assertEqual(me["settings"]["proactive_snooze_until"], "")
        out, _ = app.delegate_chat(me, "quiet hours 23:00-06:30", "quiet hours 23:00-06:30")
        self.assertIn("23:00", out)
        brief = app._brief_reply(me)
        self.assertIn("Proactive:", brief)
        st = app.proactive_status(me, now=NOW)
        self.assertEqual(st["version"], "proactive-brief-v3"); self.assertFalse(st["live"])

    def test_refusal_burns_nothing(self):
        me = home(proactive_quiet_start="08:00", proactive_quiet_end="10:00")
        me["tasks"] = [{"text": "old", "due": "2026-12-30 12:00"}]
        d = app.proactive_decision(me, now=NOW)
        self.assertFalse(app.proactive_record(me, d))
        self.assertEqual(me.get("proactive_state") or {}, {})

if __name__ == "__main__":
    unittest.main()
