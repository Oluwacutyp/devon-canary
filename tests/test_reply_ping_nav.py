import app
def test_reply_ping_not_forced_chat():
    assert "function replyPing(text,chatId)" in app.HTML  # fix59
    assert 'else replyPing(d.reply,_idemChat)' in app.HTML  # fix59
    assert 'toast("Queued' in app.HTML and 'waiting).");scrollToChat()' not in app.HTML+app.SW_JS
def test_back_only_with_inapp_stack():
    # mainnav3: dead _navStack wrapper merged away; paintBack +
    # _routeDepth is the single Back owner (see test_mainnav_back).
    assert "_navStack" not in app.HTML+app.SW_JS
    assert "function paintBack(name)" in app.HTML
    assert "history.length>1)history.back()" not in app.HTML+app.SW_JS
def test_notification_preview():
    assert 'new Notification("Devon replied"' in app.HTML
