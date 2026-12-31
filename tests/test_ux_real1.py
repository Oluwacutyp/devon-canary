"""ux-real1: rapid chat-switch desync + failure-ping asymmetry.

Broken: chatsGo dropped any chat action while busy, so tap B
then C lost C (hash/activeChat/transcript diverged, next
message landed in the wrong chat); _failPing never pinged a
same-chat failure after navigating to another page.
Fixed: chatsGo serializes on a promise chain (tap order,
last tap wins); _failPing mirrors replyPing's guard.
"""
import app


def test_chats_serialize_not_drop():
    assert "_chatsChain" in app.HTML
    assert "if(chatsBusy)return null" not in app.HTML+app.SW_JS
    assert "_chatsChain.then(run,run)" in app.HTML


def test_fail_ping_mirrors_reply_ping():
    assert ('function _failPing(text,chatId){if(curPage==="chat"'
            '&&!document.hidden') in app.HTML
    assert "_turn.pinged=true;_failPing(message,_idemChat)" in app.HTML
