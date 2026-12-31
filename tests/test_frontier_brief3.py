import datetime, os, unittest
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime.datetime(2026, 12, 31, 9, 0)

def home(**settings):
    me = app._blank()
    me["settings"]["proactive"] = True
    me["settings"].update(settings)
    return me

class Brief3(unittest.TestCase):
    def test_dismiss_exact_signal_others_still_count(self):
        me = home()
        me["tasks"] = [{"text": "old", "due": "2026-12-30 12:00"},
                       {"text": "older", "due": "2026-12-29 12:00"}]
        sigs = app.proactive_signals(me, now=NOW, include_suppressed=True)
        self.assertEqual(len(sigs), 2)
        top = sigs[0]  # severity 4 (age >= 24h) first
        out = app.proactive_signal_action(me, "dismiss", ref=top["key"], now=NOW)
        self.assertTrue(out["ok"])
        d = app.proactive_decision(me, now=NOW)
        self.assertTrue(d["send"])
        self.assertNotIn(top["label"], d["body"])
        self.assertEqual(len(d["suppressed"]), 1)
        self.assertEqual(d["severity"], 3)
        # Brief still shows it as suppressed, interrupt from active.
        b = app.frontier_brief(me, now=NOW)
        self.assertTrue(b["interrupt"])
        self.assertEqual(len(b["proactive_suppressed"]), 1)
        self.assertEqual(b["proactive_signals"][0]["options"],
                         ["mute", "dismiss"])

    def test_all_dismissed_no_push_and_undismiss(self):
        me = home(); me["tasks"] = [{"text": "old", "due": "2026-12-30 12:00"}]
        out, tool = app.delegate_chat(me, "dismiss proactive 1", "dismiss proactive 1")
        self.assertEqual(tool, "frontier.brief"); self.assertIn("Dismissed", out)
        d = app.proactive_decision(me, now=NOW)
        self.assertFalse(d["send"]); self.assertEqual(d["reason"], "all_suppressed")
        self.assertFalse(app.frontier_brief(me, now=NOW)["interrupt"])
        self.assertIn("muted/dismissed", app._brief_reply(me))
        out, _ = app.delegate_chat(me, "undismiss proactive 1", "undismiss proactive 1")
        self.assertIn("back on", out)
        self.assertTrue(app.proactive_decision(me, now=NOW)["send"])

    def test_dismiss_resurfaces_on_escalation_mute_holds(self):
        me = home(); me["tasks"] = [{"text": "old", "due": "2026-12-30 12:00"}]
        # severity 3 at NOW (21h old); dismiss it.
        self.assertTrue(app.proactive_signal_action(
            me, "dismiss", ref=1, now=NOW)["ok"])
        later = NOW + datetime.timedelta(hours=4)  # age 25h -> sev 4
        d = app.proactive_decision(me, now=later)
        self.assertTrue(d["send"]); self.assertEqual(d["severity"], 4)
        # Mute instead: holds through escalation until expiry.
        me2 = home(); me2["tasks"] = [{"text": "old", "due": "2026-12-30 12:00"}]
        out = app.proactive_signal_action(me2, "mute", ref=1, hours=2, now=NOW)
        self.assertTrue(out["ok"])
        self.assertEqual(out["entry"]["until"], "2026-12-31 11:00")
        d2 = app.proactive_decision(me2, now=NOW + datetime.timedelta(hours=1))
        self.assertFalse(d2["send"]); self.assertEqual(d2["reason"], "all_suppressed")
        d3 = app.proactive_decision(me2, now=NOW + datetime.timedelta(hours=3))
        self.assertTrue(d3["send"])  # mute expired

    def test_kind_mute_and_chat_forms(self):
        me = home(); me["eval_regressions"] = [{"id": "case-a", "failures": ["x"]}]
        out, _ = app.delegate_chat(
            me, "mute proactive kind eval_regressions 7d",
            "mute proactive kind eval_regressions 7d")
        self.assertIn("Muted", out)
        d = app.proactive_decision(me, now=NOW)
        self.assertFalse(d["send"]); self.assertEqual(d["reason"], "all_suppressed")
        # A different kind still counts.
        me["tasks"] = [{"text": "old", "due": "2026-12-30 12:00"}]
        d2 = app.proactive_decision(me, now=NOW)
        self.assertTrue(d2["send"]); self.assertNotIn("eval regression", d2["body"])
        out, _ = app.delegate_chat(me, "proactive mutes", "proactive mutes")
        self.assertIn("eval_regressions", out)
        out, _ = app.delegate_chat(
            me, "unmute proactive kind eval_regressions",
            "unmute proactive kind eval_regressions")
        self.assertIn("back on", out)
        # Timed mute by index via chat.
        out, _ = app.delegate_chat(me, "mute proactive 1 48h", "mute proactive 1 48h")
        self.assertIn("Muted", out)

    def test_refusals_mutate_nothing_no_bulk(self):
        me = home(); me["tasks"] = [{"text": "old", "due": "2026-12-30 12:00"}]
        before = list(me.get("proactive_mutes") or [])
        for action, ref in (("mute", "all"), ("dismiss", "all"),
                            ("mute", 99), ("dismiss", "deadbeefdeadbeef"),
                            ("mute", "nonsense"), ("unmute", 1)):
            out = app.proactive_signal_action(me, action, ref=ref, now=NOW)
            self.assertFalse(out["ok"], (action, ref, out))
        self.assertEqual(me.get("proactive_mutes") or [], before)
        out, _ = app.delegate_chat(me, "mute proactive all", "mute proactive all")
        self.assertIn("no bulk", out)
        self.assertEqual(me.get("proactive_mutes") or [], before)
        # Wrong-mode undo refuses and keeps the dismissal.
        self.assertTrue(app.proactive_signal_action(
            me, "dismiss", ref=1, now=NOW)["ok"])
        out = app.proactive_signal_action(me, "unmute", ref=1, now=NOW)
        self.assertFalse(out["ok"]); self.assertEqual(out["reason"], "not_muted")
        self.assertEqual(len(me["proactive_mutes"]), 1)
        # Clear is the owner's undo-all.
        out, _ = app.delegate_chat(me, "clear proactive mutes", "clear proactive mutes")
        self.assertIn("Cleared 1", out)
        self.assertEqual(me["proactive_mutes"], [])

    def test_suppressed_critical_breaks_nothing(self):
        me = home(proactive_cooldown_hours=4)
        me["tasks"] = [{"text": "old", "due": "2026-12-30 12:00"}]
        app.proactive_record(me, app.proactive_decision(me, now=NOW))
        # Critical checkpoint appears but owner dismisses it first
        # via status numbering; it must not break cooldown.
        app.delegate_enqueue(me, "pay rent")
        sigs = app.proactive_signals(me, now=NOW, include_suppressed=True)
        cp = [s for s in sigs if s["kind"] == "approval_checkpoint"][0]
        self.assertTrue(app.proactive_signal_action(
            me, "dismiss", ref=cp["key"], now=NOW)["ok"])
        me["tasks"].append({"text": "old2", "due": "2026-12-30 10:00"})
        d = app.proactive_decision(me, now=NOW + datetime.timedelta(minutes=5))
        self.assertFalse(d["send"]); self.assertEqual(d["reason"], "cooldown")

    def test_forged_sanitised_import_dropped_persistence(self):
        me = home(); me["tasks"] = [{"text": "old", "due": "2026-12-30 12:00"}]
        self.assertTrue(app.proactive_signal_action(
            me, "mute", ref=1, hours=48, now=NOW)["ok"])
        out = app._sanitize_me(me)
        self.assertEqual(len(out["proactive_mutes"]), 1)
        self.assertEqual(out["proactive_mutes"][0]["mode"], "mute")
        forged = home()
        forged["proactive_mutes"] = [
            {"scope": "signal", "mode": "mute", "kind": "overdue",
             "key": "a" * 16, "until": "2999-01-01 09:00",
             "severity": 99, "label": "x"},
            {"scope": "signal", "mode": "mute", "kind": "overdue",
             "key": "b" * 16, "until": "", "severity": 3},
            {"scope": "everything", "mode": "mute", "kind": "overdue",
             "key": "c" * 16, "until": "2027-01-01 09:00"},
            {"scope": "kind", "mode": "dismiss", "kind": "not_a_kind"},
            "junk",
        ]
        cleaned = app._sanitize_me(forged)
        self.assertEqual(len(cleaned["proactive_mutes"]), 1)
        self.assertLessEqual(cleaned["proactive_mutes"][0]["until"],
                             "2027-01-31 23:59")
        self.assertEqual(cleaned["proactive_mutes"][0]["severity"], 5)
        imp = app._import_clean({"proactive_mutes": [{"scope": "kind"}],
                                 "settings": {"theme": "aurora"}})
        self.assertNotIn("proactive_mutes", imp)

    def test_status_card_and_api_anchors(self):
        me = home(); me["tasks"] = [{"text": "old", "due": "2026-12-30 12:00"}]
        st = app.proactive_status(me, now=NOW)
        self.assertEqual(st["version"], "proactive-brief-v3")
        self.assertFalse(st["live"])
        self.assertEqual(st["signals"][0]["index"], 1)
        self.assertTrue(st["signals"][0]["key"])
        out, _ = app.delegate_chat(me, "proactive status", "proactive status")
        self.assertIn("1. overdue: old", out)
        self.assertIn("dismiss proactive 1", out)
        page, _gz, _etag = app._html_bundle()
        self.assertIn("data-pro-action", page)
        self.assertIn("/api/proactive", page)
        # API door refuses unknown refs by name.
        with self.assertRaises(ValueError):
            app.proactive_action("mute", ref="deadbeefdeadbeef")

if __name__ == "__main__":
    unittest.main()
