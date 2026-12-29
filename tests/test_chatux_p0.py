import pathlib
h=pathlib.Path("app.py").read_text()
def test_tshow_defined():
    assert "const tShow=setTimeout" in h
def test_pill_only_unseen():
    assert "else{const n=document.getElementById(\"newmsg\");if(n)n.hidden=false}})\n .observe" not in h
    assert "gap<=80" in h
def test_dedupe_inflight():
    assert "_inflightMsg" in h
def test_draft_cleared():
    assert 'devon-draft-typed-' in h and 'localStorage.removeItem("devon-draft-typed-"+_tabId)' in h  # composer9 typed drafts
