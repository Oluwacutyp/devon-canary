import app, re, subprocess, json, textwrap
H=app.HTML
def test_queue_chips_visible_not_shrunk():
    assert "#queuebar{flex:none" in H and ".qchip{flex-wrap:wrap}" in H
    assert 'bar.scrollIntoView({block:"nearest"})' in H
    for m in ("data-qup","data-qdown","data-qedit","data-qdel"): assert m in H
def test_reply_ping_badge_clickable():
    assert "navbadge" in H and "_unread++" in H
    assert "#toast.show{pointer-events:auto}" in H
    assert 'el.style.pointerEvents="auto"' in H
def test_composer_send_stop_not_clipped():
    assert '"attach mic call tts stop send"' in H
    assert "#stopbtn{grid-area:stop" in H and "min-width:78px" in H
    assert "#send{width:auto;min-width:82px" in H
def test_home_back_hidden_logo_top():
    assert 'name==="landing"||name==="office"' in H
    assert 'pg.scrollTo({top:0' in H
def test_panes_draft_sidebar():
    assert ".page:not(.active){display:none!important}" in H
    assert '"devon-draft:"+(id||"")' in H
    assert "--side:288px" in H and "Noto Color Emoji" in H
    assert "#datepill{left:auto;right:12px" in H
def test_markdown_table_renders():
    md=H[H.index("function md(t)"):H.index("function splitSuggest")]
    esc="function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;')}\n"
    js=esc+md+"\nconsole.log(md('| A | B |\\n|---|---|\\n| 1 | **x** |'))"
    out=subprocess.run(["node","-e",js],capture_output=True,text=True,timeout=30)
    assert out.returncode==0,out.stderr
    assert '<table class="mdtable">' in out.stdout and "<th>A</th>" in out.stdout
    assert "<td>1</td>" in out.stdout and "<b>x</b>" in out.stdout
