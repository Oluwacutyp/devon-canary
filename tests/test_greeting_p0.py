"""Lane K2 P0 (owner screenshot 2026-12-29 01:56): greeting took 41s
'Working it live', brief said UTC + 'teach me timezone' despite known
locale, Stoermer research next-actions polluted open tasks, brief said
'0 facts' while identity/locale were known, Hear/Copy/Save buttons huge,
Thinking showed a placeholder instead of real steps, chat crowding."""
import os, pathlib, sys, tempfile, time, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app


class GreetingFastPath(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE):
            os.remove(app.HOME_FILE)

    def test_greetings_never_planner_and_fast(self):
        for msg in ("Hey there", "hello", "hi", "hey devon", "yo",
                    "good afternoon", "good evening"):
            t0 = time.time()
            d = app.chat(msg)
            dt = time.time() - t0
            self.assertEqual(d["tool"], "greet", (msg, d["tool"], d["reply"]))
            self.assertLess(dt, 1.0, (msg, dt))
            self.assertIsNone(d["job"])

    def test_good_morning_is_greeting_not_brief_dump(self):
        d = app.chat("Good morning")
        self.assertEqual(d["tool"], "greet", d)
        self.assertNotIn("Open tasks:", d["reply"])
        self.assertNotIn("teach me", d["reply"].lower())
        self.assertNotIn("fact(s)", d["reply"])

    def test_greeting_with_real_ask_still_routes(self):
        d = app.chat("hey devon, brief me please")
        self.assertEqual(d["tool"], "briefing", d)


class BriefLocaleAndScope(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE):
            os.remove(app.HOME_FILE)

    def test_brief_uses_saved_locale_no_teach_nag(self):
        sid = app.chat("hello")["state"]["session"]
        app.settings_action("update", sid, "", {},
                            {"timezone": "Africa/Lagos", "city": "Ikere",
                             "country": "NG", "name": "Peace"})
        d = app.chat("brief me", sid)
        self.assertIn("Africa/Lagos", d["reply"])
        self.assertNotIn("UTC", d["reply"])
        self.assertNotIn("teach me", d["reply"].lower())
        # identity known -> never '0 fact(s)'
        self.assertNotIn("0 fact", d["reply"])
        self.assertNotIn("fact(s)", d["reply"])

    def test_brief_uses_browser_locale_sent_with_chat(self):
        d = app.chat("brief me", browser_tz="Africa/Lagos")
        self.assertIn("Africa/Lagos", d["reply"])
        self.assertNotIn("teach me", d["reply"].lower())

    def test_brief_scoped_clean_tasks_only_user_tasks(self):
        sid = app.chat("hello")["state"]["session"]
        app.tasks_action("add", sid, "", text="water the plants")
        # legacy planner-injected task (Stoermer shape) already in home:
        home = app.load_home()
        scope = [k for k, v in home["scopes"].items()
                 if any(t.get("text") == "water the plants"
                        for t in v.get("tasks", []))][0]
        home["scopes"][scope]["tasks"].append(
            {"text": "Confirm Stoermer's current touring status",
             "done": False, "t": "2026-12-29", "source": "job:abc123"})
        app.save_home(home)
        d = app.chat("brief me", sid)
        self.assertIn("water the plants", d["reply"])
        self.assertNotIn("Stoermer", d["reply"])
        # planner next-actions are capped (main P0) and filtered
        # from briefs (Lane K): never unbounded pollution
        me = {"tasks": []}
        plan = {"next_actions": [{"title": f"thing {i}"} for i in range(5)]}
        self.assertLessEqual(app._add_job_tasks(me, plan, "r"), 2)


class ChatDensityUi(unittest.TestCase):
    def test_no_thinking_placeholder_real_steps_only(self):
        self.assertFalse("Real steps appear here" in app.HTML+app.SW_JS)
        self.assertFalse("Working it live" in app.HTML+app.SW_JS)

    def test_message_actions_compact_icon_row(self):
        i = app.HTML.index("greeting-p0")
        block = app.HTML[i:app.HTML.index("</style>", i)]
        self.assertIn(".msgactions{display:flex;gap:4px;margin-top:6px", block)
        self.assertIn(".msgactions .mini{min-height:32px;padding:2px 10px;"
                      "font-size:12.5px;flex:0 0 auto;width:auto", block)
        self.assertIn("#chat{gap:10px", block)
        self.assertIn(".msg{padding:10px 14px", block)

    def test_browser_tz_sent_with_chat(self):
        self.assertIn("browser_tz:Intl.DateTimeFormat()"
                      ".resolvedOptions().timeZone", app.HTML)


if __name__ == "__main__":
    unittest.main()
