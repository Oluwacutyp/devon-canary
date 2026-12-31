"""frontier-authority1: authority ladder + proactive consumer +
tap-latency coalescing + /start landing paint.
Broken before: brief interrupt flag had no consumer (background
push was storage-order, burned the day on empty mornings, fired
at 23:00), authority implicit, queued chat taps each fetched,
deep-link chat painted only after fetch."""
import os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app

NOW = datetime(2026, 12, 31, 9, 0)
def me(**kw):
    base = {"settings": {"proactive": True, "authority": "recommend"},
            "tasks": [], "reminders": []}
    base.update(kw); return base
URGENT = me(tasks=[{"text": "Pay rent", "done": False, "due": "2026-12-30"}])

class AuthorityLadder(unittest.TestCase):
    def test_shape_classification(self):
        self.assertEqual(app.authority_required("Pay rent"), "delegate")
        self.assertEqual(app.authority_required("Send the email"), "delegate")
        self.assertEqual(app.authority_required("Draft a plan"), "prepare")
        self.assertEqual(app.authority_required("Add a reminder"), "execute")
        self.assertEqual(app.authority_required("Water plants"), "recommend")
    def test_ceiling_and_delegate_never_silent(self):
        obs = me(settings={"authority": "observe"})
        self.assertFalse(app.authority_allows(obs, "recommend"))
        dele = me(settings={"authority": "delegate"})
        self.assertTrue(app.authority_allows(dele, "execute"))
        self.assertFalse(app.authority_allows(dele, "delegate"))
        self.assertTrue(app.authority_allows(dele, "delegate", approved=True))
        self.assertEqual(app.authority_ceiling(me(settings={"authority": "bogus"})),
                         "recommend")
    def test_brief_carries_authority(self):
        b = app.frontier_brief(URGENT, now=NOW)
        self.assertEqual(b["authority"], "recommend")
        self.assertEqual(b["items"][0]["authority_required"], "delegate")
        self.assertIn("Authority ceiling: recommend", app._brief_reply(URGENT))
    def test_settings_roundtrip_and_reject(self):
        st = app.settings_action("set", session="auth1",
                                 settings={"authority": "prepare"})
        self.assertEqual(st["settings"]["authority"], "prepare")
        with self.assertRaises(ValueError):
            app.settings_action("set", session="auth1",
                                settings={"authority": "god"})

class ProactiveConsumer(unittest.TestCase):
    def test_only_when_it_counts(self):
        d = app.proactive_decision(me(tasks=[{"text": "Water plants",
                                              "done": False}]), now=NOW)
        self.assertFalse(d["send"]); self.assertEqual(d["reason"], "nothing_counts")
    def test_interrupt_sends_with_next_step(self):
        d = app.proactive_decision(URGENT, now=NOW)
        self.assertTrue(d["send"]); self.assertIn("overdue", d["body"])
        self.assertIn("approval", d["body"]); self.assertEqual(d["url"], "/#/chat")
    def test_quiet_hours_and_observe_and_off(self):
        self.assertEqual(app.proactive_decision(
            URGENT, now=datetime(2026, 12, 31, 23, 0))["reason"], "quiet_hours")
        self.assertEqual(app.proactive_decision(
            URGENT, now=datetime(2026, 12, 31, 6, 0))["reason"], "quiet_hours")
        obs = me(settings={"proactive": True, "authority": "observe"},
                 tasks=URGENT["tasks"])
        self.assertEqual(app.proactive_decision(obs, now=NOW)["reason"],
                         "authority_observe_only")
        off = me(settings={"proactive": False}, tasks=URGENT["tasks"])
        self.assertEqual(app.proactive_decision(off, now=NOW)["reason"],
                         "proactive_off")
    def test_dedupe_fingerprint_not_day_burn(self):
        d = app.proactive_decision(URGENT, now=NOW)
        sent = dict(URGENT, proactive_day=d["day"], proactive_fp=d["fingerprint"])
        self.assertEqual(app.proactive_decision(sent, now=NOW)["reason"],
                         "already_sent")
        # new urgency same day (different fingerprint) still fires
        worse = dict(sent, tasks=URGENT["tasks"] + [
            {"text": "Call bank", "done": False, "due": "2026-12-29"}])
        self.assertTrue(app.proactive_decision(worse, now=NOW)["send"])

class TapAndLanding(unittest.TestCase):
    SRC = open(os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "app.py")).read()
    def test_superseded_select_coalesced(self):
        self.assertIn("_selectSeq", self.SRC)
        self.assertIn("superseded:true", self.SRC)
        self.assertIn("newer tap owns the landing", self.SRC)
    def test_instant_tap_paint_and_start_landing(self):
        self.assertIn("instant tap paint", self.SRC)
        self.assertIn('showPage("chat",true); /* start landing', self.SRC)
    def test_background_tick_consumes_decision(self):
        self.assertIn("proactive_decision(me, now=loc.replace(tzinfo=None))",
                      self.SRC)
        self.assertNotIn("🌅 Devon — today", app._HTML_SHELL+app.SW_JS)

if __name__ == "__main__":
    unittest.main()
