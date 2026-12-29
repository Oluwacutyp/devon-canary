import app
def test_reply_ping_not_forced_chat():
    assert "function replyPing(text)" in app.HTML
    assert 'else replyPing(d.reply)' in app.HTML
    assert 'toast("Queued' in app.HTML and 'waiting).");scrollToChat()' not in app.HTML
def test_back_only_with_inapp_stack():
    assert "_navStack" in app.HTML
    assert 'name==="landing"||!_navStack.length' in app.HTML
    assert "history.length>1)history.back()" not in app.HTML
def test_notification_preview():
    assert 'new Notification("Devon replied"' in app.HTML
