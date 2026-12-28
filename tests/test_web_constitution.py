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
        self.assertIn('"web": "fullscreen-chat+hash-nav+autoscroll-pin+thinking-call-artifact+control-races+settings-truth+residual-truth+focus-truth+typed-truth+ime-enter+artifact-truth+ime229+focus-honesty-v9+safari-compend+ambig-reconcile+focus-away-v10+compend-oneshot+reconcile-verify+hero-accept-v11+ime-sig+away-rect+acct-reconcile+hero-seq-v12+ime-spent+away-wheel+save-identity+rename-ws+hero-el-v13+ime229-recreated+away-pagedown+home-id+guest-home+hero-deleg-v14+ime-clearer-text+away-arrows+acctrel-no-samename+home-hmac+artgo-refocus-btn-v15+away-act-ctl+acctrel-scope+home-stablekey+refocus-btn-first-v16+scope-id+partial-render-identity+receipt-warning-truth-v17+identity-key-decoupled+stale-render-gen+cache-identity-strip-v18+legacy-sunset+cache-allowlist+switch-clear+empty-capture-baseline-v19+cache-expiry-bind+tombstone-prune+sw-flush-mutex+toast-switch-clear-v20+sunset-marker+union-cap+pending-lock+cache-staletab+expiry-render+oldsw-clear+toast-gen-v21+sunset-sidecar+save-failclosed+shown-ledger+cache-mac+swlock-toast-v22+sunset-multisidecar+cache-sanity+switch-intent-v23+sunset-dirparent+cache-scopebind+swseq-sessionlock+home-symlink-v24"', src)

    def test_no_fake_scene_claims(self):
        # thinking/call/artifact seams are Merlin's lane; UI must not claim them done
        self.assertNotIn("thinking-state-machine-live", app.HTML)
        self.assertNotIn("call-fixed-live", app.HTML)

    def test_esc_never_ends_call_and_ended_phase(self):
        h=app.HTML
        self.assertNotIn("if(callOn)endCall()",h)
        self.assertIn('setPhase("ended")',h)
    def test_thinking_turn_id_and_stream(self):
        h=app.HTML
        self.assertIn("startThinking(idem)",h)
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
