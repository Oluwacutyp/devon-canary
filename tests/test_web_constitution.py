import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class WebConstitution(unittest.TestCase):
    def test_fullscreen_chat_button_real_state(self):
        h = app.HTML
        self.assertIn('id="fullbtn"', h)
        self.assertIn('aria-pressed="false"', h)
        self.assertIn("requestFullscreen", h)
        self.assertIn("exitFullscreen", h)
        self.assertIn("fullscreenchange", h)
        self.assertIn("#talk.fullscreen", h)
        self.assertIn("toggleFull", h)

    def test_hash_page_navigation_real(self):
        h = app.HTML
        self.assertIn("hashchange", h)
        self.assertIn("Object.hasOwn(PAGES,name)", h)
        self.assertIn('data-page="chat"', h)
        for page in ("landing", "chat", "search", "artifacts", "tasks",
                     "memory", "notes", "settings", "account"):
            self.assertIn(page + ":1", h)
        self.assertIn("document.body.dataset.scene=name", h)
        self.assertIn("const _showPage=showPage", h)

    def test_autoscroll_pin_unpin(self):
        h = app.HTML
        self.assertIn("chatPinned", h)
        self.assertIn("maybeScroll(who)", h)
        self.assertIn('id="newmsg"', h)
        self.assertIn("gap<80", h)
        # add() must not unconditionally yank scroll anymore
        self.assertNotIn("chatEl.scrollTop=chatEl.scrollHeight;return d}", h)
        self.assertIn("if(force||chatPinned)pinChat()", h)

    def test_health_advertises_web_surface(self):
        src = open(os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "app.py")).read()
        self.assertIn('"web": "fullscreen-chat+hash-nav+autoscroll-pin+thinking-call-artifact-v1"', src)

    def test_no_fake_scene_claims(self):
        # thinking/call/artifact seams are Merlin's lane; UI must not claim them done
        self.assertNotIn("thinking-state-machine-live", app.HTML)
        self.assertNotIn("call-fixed-live", app.HTML)

if __name__ == "__main__":
    unittest.main()
