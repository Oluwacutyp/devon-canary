import pathlib
h=(pathlib.Path(__file__).resolve().parent.parent/"app.py").read_text()  # fix131: cwd-independent

# real22: negative pins must check served shell/SW, not raw app.py
# (real13 factoring can hide a forbidden string from raw source).
try:
 import ast as _ast22,re as _re22
 _t22=_ast22.parse(h);_k22=[n for n in _t22.body if (isinstance(n,_ast22.FunctionDef) and n.name=='_cap13e') or (isinstance(n,_ast22.Assign) and isinstance(n.targets[0],_ast22.Name) and (n.targets[0].id in ('SW_JS','_HTML_SHELL','_CAP16','_CAP17','_N','_F','_T') or _re22.match(r'_CAP13_\d+$',n.targets[0].id)))]
 _ns22={};exec(compile(_ast22.Module(body=_k22,type_ignores=[]),'app','exec'),_ns22);SERVED=_ns22.get('_HTML_SHELL','')+'\n'+_ns22.get('SW_JS','')
except Exception:
 SERVED=h
def test_tshow_defined():
    assert "const tShow=setTimeout" in h
def test_pill_only_unseen():
    assert "else{const n=document.getElementById(\"newmsg\");if(n)n.hidden=false}})\n .observe" not in SERVED
    assert "gap<=80" in h
def test_dedupe_inflight():
    assert "_inflightMsg" in h
def test_draft_cleared():
    assert 'devon-draft-typed-' in SERVED and 'localStorage.removeItem("devon-draft-typed-"+_tabId)' in SERVED  # real23: served, real13 factoring splits raw  # composer9 typed drafts
