import os, re, sys, tempfile, unittest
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
        # mainnav3 merged constitution+seamless+route wrappers into
        # the single renderer; _showPage pin superseded (fix49)
        self.assertIn("const _renderPane=showPage", h)
        self.assertIn("showPage=function(name,fromHash)", h)

    def test_autoscroll_pin_unpin(self):
        h = app.HTML
        self.assertIn("chatPinned", h)
        self.assertIn("maybeScroll(who,gapBefore)", h)  # gapBefore pin supersedes
        self.assertIn('id="newmsg"', h)
        self.assertIn("gap<=80", h)
        # add() must not unconditionally yank scroll anymore
        self.assertNotIn("chatEl.scrollTop=chatEl.scrollHeight;return d}", h+app.SW_JS)
        self.assertIn("if(force||chatPinned)pinChat()", h)

    def test_health_advertises_web_surface(self):
        src = open(os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "app.py")).read()
        m=re.search(r'"web": "([^"]+)"', src); self.assertTrue(m)
        self.assertTrue(m.group(1).startswith("fullscreen-chat+hash-nav+autoscroll-pin+"))
        self.assertIn("+home-symlink-v24+", m.group(1))  # v24 prefix kept, string extended to v93
        self.assertRegex(m.group(1), r"-v\d+$")  # extended past v93 (web94)

    def test_no_fake_scene_claims(self):
        # thinking/call/artifact seams are Merlin's lane; UI must not claim them done
        self.assertNotIn("thinking-state-machine-live", app.HTML+app.SW_JS)
        self.assertNotIn("call-fixed-live", app.HTML+app.SW_JS)

    def test_esc_never_ends_call_and_ended_phase(self):
        h=app.HTML
        self.assertNotIn("if(callOn)endCall()",h+app.SW_JS)
        self.assertIn('setPhase("ended")',h)
    def test_thinking_turn_id_and_stream(self):
        h=app.HTML
        self.assertIn("startThinking(idem,msg)",h)  # msg arg supersedes
        self.assertIn("function thinkingStream(turnId,chunk)",h)
        self.assertIn("row.dataset.turn=turnId",h)
    def test_speak_sentence_chunking_mute_pauses(self):
        h=app.HTML
        self.assertIn("function speakChunks(t)",h)
        self.assertIn("speakGen++;",h)
        self.assertIn("recogRetries<1",h)
    def test_artifact_version_close(self):
        h=app.HTML
        self.assertIn("data-artversion=",h);self.assertIn("data-artclose=",h)
        src=open(app.__file__).read();self.assertIn('"version": 1',src)

if __name__ == "__main__":
    unittest.main()
