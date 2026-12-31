import app
H=app.HTML
def test_boot_css_cannot_pin_stale_pane():
    assert 'html[data-boot="' not in H+app.SW_JS
    assert "html:not([data-routed])[data-boot=" in H
    assert 'delete document.documentElement.dataset.boot' in H
def test_single_route_renderer():
    assert "window._renderRoute=function()" in H
    # mainnav3: duplicate hashchange listeners merged to one owner
    assert H.count('addEventListener("hashchange"')==1
    assert 'addEventListener("hashchange",()=>window._renderRoute())' in H
    assert 'addEventListener("popstate"' in H
    # route guarantees exactly the routed pane active
    assert 'pg.classList.toggle("active",pg.id==="page-"+name)' in H
def test_back_forward_exact():
    assert "if(_routeDepth>0)history.back()" in H
    assert "devonDepth:_routeDepth" in H
    assert "_routeFromHistory" in H  # history chat switch pushes no duplicate
def test_logo_home_and_scroll_restore():
    assert '_crumbLogo.onclick=()=>showPage("landing")' in H
    assert '"devon-scroll"' in H and "pageScroll[name]||0" in H
    assert 'history.scrollRestoration="manual"' in H
def test_reload_bottom_away_marker():
    assert "Completed while you were away" in H
    assert '"devon-away"' in H and "_bootRestorePending" in H
def test_reply_ping_and_design_preserved():
    assert "function replyPing(text,chatId)" in H  # fix61: stale pin, fix59 routed ping to reply chat
    assert "devon-design-system-v1" in H
