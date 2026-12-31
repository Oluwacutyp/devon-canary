import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
H=app.HTML
class NavResidualsFix63(unittest.TestCase):
    def test_door_send_fresh_chat_even_mid_reply(self):
        i=H.index("async function doorSend(msg)")
        seg=H[i:i+700]
        # door always starts a fresh chat first; the job then queues
        # bound to that fresh chat instead of the open thread
        self.assertTrue('await chatsGo("new","","")' in seg)
        self.assertTrue(seg.index('chatsGo("new"') < seg.index("send(msg)"))
        self.assertFalse("queue in place" in seg)
        self.assertTrue("scrollToChat()" in seg)
    def test_away_failure_pings_and_routes_to_job_chat(self):
        self.assertTrue("function _failPing(text,chatId)" in H)
        i=H.index("function _failPing(text,chatId)")
        seg=H[i:i+900]
        self.assertTrue("_goReplyChat(chatId)" in seg)
        self.assertTrue("String(chatId)===String(activeChat)" in seg)
        # fetch try/catch failures go through the away-aware wrapper
        self.assertTrue("const _fail=" in H)
        self.assertTrue("_failPing(message,_idemChat)" in H)
    def test_away_failure_refills_job_chat_draft_not_viewed(self):
        self.assertTrue("function _refillForChat(msg,chatId)" in H)
        i=H.index("function _refillForChat(msg,chatId)")
        seg=H[i:i+600]
        self.assertTrue("_draftKey(chatId)" in seg)
        self.assertTrue("_refillComposer(msg)" in seg)
        # main send catch refills per job chat, never the viewed chat
        self.assertTrue(H.count("_refillForChat(msg,_idemChat)")>=2)
    def test_all_inflight_turns_captured_not_latest_only(self):
        self.assertTrue("let _turnList=[]" in H)
        i=H.index("function _captureTurnNodes()")
        seg=H[i:i+400]
        self.assertTrue("_turnList.forEach" in seg)
        j=H.index("function _restoreTurnNodes(st)")
        seg2=H[j:j+1600]
        self.assertTrue("_turnList" in seg2)
        self.assertTrue("t.done" in seg2)
        # each send registers its turn; settled turns prune, cap held
        self.assertTrue("_turnList.push(_turn)" in H)
        self.assertTrue("_turn.done=true" in H)
    def test_offline_away_nodes_detached_to_turn(self):
        # pre-kids snapshot unconditional; detach keyed on job chat
        # vs viewed chat at settle time, not only away-at-start
        self.assertTrue("const _preKids=Array.from(chatEl.children);" in H)
        self.assertFalse("const _preKids=_awayChat?" in H+app.SW_JS)
        self.assertTrue('String(_turn.chat||"")!==String(activeChat||"")' in H)
    def test_fix59_guarantees_preserved(self):
        self.assertTrue("function replyPing(text,chatId)" in H)
        self.assertTrue("replyPing(d.reply,_idemChat)" in H)
        i=H.index("function showStateChat(st,keepScroll,newMsgs)")
        seg=H[i:i+1400]
        self.assertTrue("_captureTurnNodes()" in seg)
        self.assertTrue("_restoreTurnNodes(st)" in seg)
        self.assertTrue('chat:(typeof activeChat!=="undefined"?activeChat:"")' in H)
        self.assertTrue("if(!_awayChat)scrollToChat();" in H)
if __name__=="__main__": unittest.main()
