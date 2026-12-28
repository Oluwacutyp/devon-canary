import os, sys, unittest
os.environ.setdefault("DEVON_MOCK", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class DemoScript(unittest.TestCase):
    def setUp(self):
        app.reset_state_for_tests() if hasattr(app, "reset_state_for_tests") else None
    def test_chat_script_beats_fallbacks_blockers(self):
        d = app.chat("demo script")
        self.assertEqual(d["tool"], "demo.script")
        ds = d["state"]["demo_script"]
        self.assertEqual(ds["version"], "demo-script-v1")
        self.assertEqual(ds["seconds"], 60)
        self.assertEqual(len(ds["beats"]), 5)
        for b in ds["beats"]:
            self.assertTrue(b["say"] and b["show"] and b["fallback"])
        self.assertIn("plan, not proof", ds["honest"])
        self.assertEqual(ds["demo_ready"], not ds["blockers"])
        self.assertIn("?demo=1", " ".join(ds["preflight"]))
    def test_script_does_not_mutate_or_earn(self):
        d1 = app.chat("judge run"); sid = d1["state"]["session"]
        before = d1["state"]["judge_run"]["progress"]
        d2 = app.chat("demo script", sid)
        self.assertEqual(d2["state"]["judge_run"]["progress"], before)
        self.assertFalse(d2["state"]["tasks"])
    def test_aliases(self):
        for phrase in ("judge script", "60 second script", "demo evidence"):
            self.assertEqual(app.chat(phrase)["tool"], "demo.script", phrase)
    def test_state_mirrors(self):
        st = app.personal_state("")
        self.assertIn("demo_script", st)
        self.assertEqual(st["demo_script"]["beats"][0]["t"], "0-12s")

class A11yMobile(unittest.TestCase):
    def test_landmarks_labels_skip(self):
        h = app.HTML
        for needle in ('class="skip" href="#q"', '<main class="layout"',
                       'role="log"', 'aria-label="Conversation with Devon"',
                       'for="q"', 'for="k"', 'for="jcontent"', 'for="jmode"',
                       'aria-labelledby="h-judge"', 'role="status"',
                       'aria-hidden="true"'):
            self.assertIn(needle, h)
    def test_focus_motion_touch_mobile(self):
        h = app.HTML
        for needle in (":focus-visible", "prefers-reduced-motion",
                       "min-height:44px", "@media(max-width:640px)",
                       "38dvh", "position:sticky", 'name="theme-color"',
                       'name="description"'):
            self.assertIn(needle, h)
    def test_script_card_rendered_escaped(self):
        h = app.HTML
        self.assertIn('id="script"', h)
        self.assertIn("esc(b.say)", h)
        self.assertIn("plan, not proof", h)

if __name__ == "__main__":
    unittest.main()

class FreshScriptEarns(unittest.TestCase):
    def test_say_lines_earn_judge_5_of_5(self):
        d = app.chat("demo script"); sid = d["state"]["session"]
        for say in ("my name is Ada, remember that rent is the 1st",
                    "add task: ship the fix",
                    "no — rent is the 3rd, and never comment without asking",
                    "run my morning now", "show proof"):
            last = app.chat(say, sid)
        self.assertEqual(last["state"]["judge_run"]["progress"], "5/5")
        self.assertIn("brain_not_live", last["state"]["proof"]["blockers"])
        self.assertFalse(last["state"]["proof"]["demo_ready"])
