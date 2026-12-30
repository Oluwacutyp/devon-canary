import app
H = app.HTML

def test_global_hidden_guard_beats_display_classes():
    # Root cause: .smallbtn{display:inline-flex} overrode UA [hidden]
    # rule, so Back rendered on landing despite hidden=true.
    assert "[hidden]{display:none!important}" in H
    assert H.index("[hidden]{display:none!important}") < H.index(".smallbtn{min-height:44px")

def test_backbtn_and_installbtn_start_hidden():
    assert '<button class="smallbtn" id="backbtn" type="button" hidden>' in H
    assert '<button class="smallbtn" id="installbtn" type="button" hidden>' in H

def test_single_back_owner_rules():
    assert "function paintBack(name)" in H
    assert 'name==="landing"||name==="office"||name==="home"' in H
    assert "bb.hidden=true;return" in H
    assert "paintBack(name);" in H

def test_deep_link_subpage_gets_labelled_home():
    assert '_routeDepth>0?"\\u2190 Back":"\\u2190 Home"' in H
    assert 'else showPage("landing")' in H

def test_back_with_depth_uses_real_history():
    assert "if(_routeDepth>0)history.back()" in H

def test_route_sync_and_aria_preserved():
    assert 'b.setAttribute("aria-current","page")' in H
    assert "window._renderRoute=function()" in H
    assert "pageScroll[name]||0" in H
