import app


def test_queue_visible_chips_with_controls():
    assert 'id="queuebar"' in app.HTML
    assert "function _queuePaint()" in app.HTML
    assert "Queued '+sendQueue.length" in app.HTML
    for marker in ("data-qup", "data-qdown", "data-qedit", "data-qdel"):
        assert marker in app.HTML


def test_queue_edit_cancel_reorder_persist():
    assert "function _queueMove(id,dir)" in app.HTML
    assert "function _queueCancel(id)" in app.HTML
    assert "function _queueEditSave(id)" in app.HTML
    # cancel marks done so cross-tab merge cannot resurrect it
    assert "devon-send-queue-done" in app.HTML
    # reorder survives merge via ord, not just array order
    assert "(a.ord-b.ord)" in app.HTML
    # inline edit never touches the composer draft
    edit = app.HTML.split("function _queueEditSave")[1].split("function stopCurrent")[0]
    assert "q.value" not in edit


def test_queue_cap_honest():
    assert "const QUEUE_CAP=3" in app.HTML
    assert "sendQueue.length>=QUEUE_CAP" in app.HTML
    assert 'Queue full ("+QUEUE_CAP+"/"+QUEUE_CAP+")' in app.HTML
    assert "your fresh draft is kept" in app.HTML


def test_stop_current_aborts_request():
    assert 'id="stopbtn"' in app.HTML
    assert "function stopCurrent()" in app.HTML
    assert "_inflightAbort.abort()" in app.HTML
    assert "signal:c.signal" in app.HTML  # fix109: abort controller renamed c
    assert "Stopped. That request was cancelled here" in app.HTML
    assert "may still finish it on the server" in app.HTML


def test_toast_top_not_covering_composer_buttons():
    assert "#toast{top:calc(72px + env(safe-area-inset-top));bottom:auto}" in app.HTML

def test_queue_edit_claimed_guard_and_stop_offline():
    edit = app.HTML.split("function _queueEditSave")[1].split("function stopCurrent")[0]
    assert "_queueRunning(sendQueue[i])" in edit
    assert "already running" in edit
    assert "nothing was queued offline" in app.HTML
    assert "_stopRequested?null:await queueOp" in app.HTML

def test_queue_move_claimed_guard():
    move = app.HTML.split("function _queueMove")[1].split("function _queueCancel")[0]
    assert "a.claim" in move and "b.claim" in move
    assert "already running" in move
