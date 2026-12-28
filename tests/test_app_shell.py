"""App-shell: landing first, chat app on start, back to landing.

Owner 2026-12-28: Skip-for-now did nothing; nothing may be decoration.
Root cause was the call overlay defined AFTER the script: wiring
callend threw at top level and every later handler (skip, nav, search,
chips, attach, export, initial state fetch) never attached.
"""
import os, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app

HTML = app.HTML
SCRIPT = HTML.split("<script>", 1)[1].split("</script>", 1)[0]
BODY = HTML.split("<script>", 1)[0]
DYNAMIC_IDS = {  # rendered by JS templates, wired where rendered
    "au", "ap", "login", "register", "logout", "acctmsg", "newtask",
    "addtask", "cleardone", "threadsearch", "set-name", "set-city",
    "set-tz", "set-lang", "set-theme", "set-style", "set-voice",
    "set-motion", "set-save", "exportdata", "recovery", "logoutall",
    "delacct", "resetpw", "setmsg", "perm-install", "perm-notify",
    "perm-test", "perm-mic", "perm-geo", "perm-bg", "perm-persist",
    "perm-proactive", "permmsg", "browser-snap", "browser-watch",
}

class Shell(unittest.TestCase):
    def test_call_overlay_before_script(self):
        self.assertLess(HTML.index('id="call"'), HTML.index("<script>"))
        self.assertLess(HTML.index('id="callend"'), HTML.index("<script>"))

    def test_landing_first_chat_second_back(self):
        self.assertIn('class="page active" id="page-landing"', HTML)
        self.assertIn('class="page" id="page-chat"', HTML)
        for n in ("startchat", "backbtn", "showPage(\"landing\")",
                  "showPage(\"chat\")"):
            self.assertIn(n, HTML)
        self.assertIn("height:100dvh", HTML)
        self.assertIn("overflow:hidden", HTML)

    def test_every_getelementbyid_exists(self):
        ids = set(re.findall(r'id="([^"]+)"', HTML))
        refs = set(re.findall(r'getElementById\("([^"]+)"\)', SCRIPT))
        missing = refs - ids - DYNAMIC_IDS
        self.assertEqual(missing, set(), f"null-ref ids: {missing}")

    def test_every_static_button_wired(self):
        for m in re.finditer(r"<button([^>]*)>", BODY):
            attrs = m.group(1)
            wired = ("onclick=" in attrs or "data-door=" in attrs
                     or "data-page=" in attrs or "data-tab=" in attrs
                     or re.search(r'id="([^"]+)"', attrs)
                     and re.search(r'id="([^"]+)"', attrs).group(1) in SCRIPT)
            self.assertTrue(wired, f"unwired button: {attrs[:80]}")

    def test_skip_and_onboard_modal(self):
        self.assertIn('class="modal" id="onboard"', HTML)
        self.assertIn('getElementById("ob-skip").onclick', SCRIPT)
        self.assertIn('classList.remove("open")', SCRIPT)

    def test_no_decoration_hits_and_logoutall(self):
        self.assertIn('class="hitbtn"', SCRIPT)  # search hits are buttons
        self.assertIn('action!=="logout_all"', SCRIPT)
        self.assertIn("unhandledrejection", SCRIPT)

    def test_notes_journal_fact_apis(self):
        sid = app.personal_state("")["session"]
        st = app.notes_action("add", sid, text="shell note")
        self.assertTrue(any(n["text"] == "shell note" for n in st["notes"]))
        st = app.notes_action("journal_add", sid, text="shell journal")
        self.assertTrue(any(j["text"] == "shell journal" for j in st["journal"]))
        idx = [i for i, n in enumerate(st["notes"]) if n["text"] == "shell note"][0]
        st = app.notes_action("delete", sid, index=idx)
        self.assertFalse(any(n["text"] == "shell note" for n in st["notes"]))

if __name__ == "__main__":
    unittest.main()
