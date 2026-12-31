import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class ThinkingSeam(unittest.TestCase):
    def test_wait_row_settled_in_place_exactly_once(self):
        h = app.HTML
        self.assertIn("function startThinking(turnId,msg)", h)
        self.assertIn("row.dataset.settled", h)
        self.assertIn("wait.settle(d.reply,d.suggestions,d.thinking,d.job,d.browser_card)", h)
        self.assertIn("wait.fail(", h)
        self.assertNotIn("wait.remove()", h+app.SW_JS)  # no row swap, no duplicate reply
        self.assertIn("appendSuggests(row,opts);appendDevonActions(row,text)", h)
        self.assertIn("anchor.dataset.suggests", h)
        self.assertIn("d.dataset.actions", h)

class CallSeam(unittest.TestCase):
    def test_call_state_machine(self):
        h = app.HTML
        for ph in ("connecting", "greeting", "listening", "thinking",
                   "speaking", "muted", "ended"):
            self.assertIn('setPhase("%s")' % ph, h)
        self.assertIn("callGen++", h)  # stale async turns cannot resurrect
    def test_mic_fail_closes_call(self):
        h = app.HTML
        self.assertIn('callOn=false;setPhase("ended")', h)
        self.assertIn('callEl.classList.remove("open")', h)
    def test_greeting_before_listen_no_overlap(self):
        h = app.HTML
        self.assertIn('await speak("Hey, it\'s Devon. Talk to me.")', h)
        self.assertNotIn("setTimeout(()=>{if(callOn)listen()},900)", h+app.SW_JS)
    def test_recog_stall_watchdog_and_restart(self):
        h = app.HTML
        self.assertIn("recogWatch=setTimeout", h)
        self.assertIn("recogRetries<1", h)
        self.assertIn("r.onend=", h)
    def test_mute_stops_capture_unmute_only_when_safe(self):
        h = app.HTML
        self.assertIn("stopRecog();stopCallRec()", h)
        self.assertIn("listenPending", h)
        self.assertIn('aria-pressed",String(callMuted)', h)
    def test_silence_aware_chunking(self):
        h = app.HTML
        self.assertIn("createAnalyser", h)
        self.assertIn("Date.now()-quietSince>1200", h)
        self.assertIn("el>15000", h)

class ArtifactSeam(unittest.TestCase):
    def test_open_state_preserved_across_render(self):
        h = app.HTML
        self.assertIn("const openArtifacts=new Set()", h)
        self.assertIn("data-artid=", h)
        self.assertIn('openArtifacts.has(a.id)?" open":""', h)
        self.assertIn('addEventListener("toggle"', h)
    def test_identity_stable_and_deduped(self):
        me = app._blank()
        a = app._save_artifact(me, "T", "body", "reply")
        b = app._save_artifact(me, "T", "body", "reply")
        self.assertEqual(a["id"], b["id"])
        self.assertEqual(len(me["artifacts"]), 1)
        c = app._save_artifact(me, "T", "other", "reply")
        self.assertNotEqual(a["id"], c["id"])
    def test_legacy_missing_and_duplicate_ids_repaired(self):
        me = app._blank()
        me["artifacts"] = [{"title": "Old", "content": "x", "created": "t"},
                           {"id": "dup", "title": "A", "content": "1"},
                           {"id": "dup", "title": "B", "content": "2"}]
        rows = app._artifact_rows(me)
        ids = [r["id"] for r in rows]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(ids))
        again = [r["id"] for r in app._artifact_rows(me)]
        self.assertEqual(sorted(ids), sorted(again))  # stable across renders

if __name__ == "__main__":
    unittest.main()
