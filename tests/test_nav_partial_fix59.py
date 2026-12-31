import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
H=app.HTML
class NavPartialFix59(unittest.TestCase):
    def test_chat_switch_and_new_chat_not_blocked_mid_reply(self):
        self.assertFalse("Wait for Devon to finish this reply before switching chats." in H+app.SW_JS)
        self.assertFalse("Wait for Devon to finish this reply before starting a new chat." in H+app.SW_JS)
        i=H.index("async function selectChat(id)")
        self.assertFalse("sendQueue.length" in H[i:i+220])
    def test_turn_nodes_survive_repaint_and_away_drain(self):
        self.assertTrue("let _turnNodes=null" in H)
        self.assertTrue("function _captureTurnNodes(" in H)
        self.assertTrue("function _restoreTurnNodes(" in H)
        # repaint no longer skipped wholesale while inflight
        i=H.index("function showStateChat(st,keepScroll,newMsgs)")
        seg=H[i:i+1400]
        self.assertTrue("_captureTurnNodes()" in seg)
        self.assertTrue("_restoreTurnNodes(st)" in seg)
        self.assertFalse('if(!(typeof inflight!=="undefined"&&inflight)){' in seg)
        # away queue drain does not yank to chat or pollute other transcript
        self.assertTrue("const _awayChat=!!(_qChat&&String(_qChat)!==String(activeChat||\"\"))" in H)
        self.assertTrue("if(!_awayChat)scrollToChat();" in H)
    def test_reply_ping_routes_to_reply_chat(self):
        self.assertTrue("function replyPing(text,chatId)" in H)
        self.assertTrue("function _goReplyChat(id)" in H)
        i=H.index("function replyPing(text,chatId)")
        seg=H[i:i+1100]
        self.assertTrue("String(chatId)===String(activeChat)" in seg)
        self.assertTrue("_goReplyChat(chatId)" in seg)
        self.assertTrue("replyPing(d.reply,_idemChat)" in H)
        # away completion settles detached row (no leaked thinking interval)
        self.assertTrue("wait.settle(d.reply,d.suggestions,d.thinking,d.job,d.browser_card);replyPing(d.reply,_idemChat);return d" in H)
    def test_thinkpill_goes_to_working_chat_and_live_region(self):
        self.assertTrue('id="thinkpill" type="button" hidden role="status" aria-live="polite"' in H)
        i=H.index("function _paintThinkPill()")
        seg=H[i:i+700]
        self.assertTrue("_goReplyChat(" in seg)
        self.assertTrue("_inflightChat" in seg)
        self.assertTrue("sendQueue[0]" in seg)
    def test_nav_polish_layer_fix59(self):
        self.assertTrue("nav-ux-fix59" in H)
        for tok in (".navbtn.active{box-shadow:inset 3px 0 0",
                    ".navbtn:focus-visible,.tabbtn:focus-visible,#thinkpill:focus-visible",
                    ".tabbtn.active::after",
                    ".navhead{",
                    ".door{transition:",
                    "@media(prefers-reduced-motion:reduce){#thinkpill{animation:none}"):
            self.assertTrue(tok in H)
    def test_queue_still_visible_and_bound_to_chat(self):
        # follow-ups queue visibly (pill + queuebar) and stay chat-bound
        self.assertTrue("Queued " in H)
        self.assertTrue('chat:(typeof activeChat!=="undefined"?activeChat:"")' in H)
        self.assertTrue('id="queuebar"' in H)
if __name__=="__main__": unittest.main()
