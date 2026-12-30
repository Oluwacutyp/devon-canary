import re

import app

H = app.HTML


def test_single_selectchat_owner_no_wrappers():
    # mainnav5: base + seamless hash wrapper + draft wrapper -> one owner
    # preserving queue guard, per-chat draft, hash sync, scroll pin.
    assert H.count("async function selectChat(id)") == 1
    assert "selectChat=async function" not in H
    assert "_selectChatSeamless" not in H
    assert "Wait for Devon to finish this reply before switching chats." in H
    assert 'const _draftKey=id=>"devon-draft:"+(id||"");' in H
    assert 'localStorage.getItem(_draftKey(id))' in H
    assert 'location.hash!=="#/chat/"+id' in H
    assert "window._routeFromHistory" in H


def test_single_replyping_owner_badge_merged():
    assert H.count("function replyPing(text)") == 1
    assert "replyPing=function" not in H
    assert "let _unread=0;" in H
    assert "function _paintUnread()" in H
    assert "_unread++;_paintUnread();" in H
    # badge clears when chat opens; ping never forces navigation
    assert 'if(name==="chat"){_unread=0;_paintUnread()}' in H
    assert 'if(curPage==="chat"&&!document.hidden)return;' in H
    assert "9000" in H  # 9s toast hold preserved


def test_single_queuepaint_owner_growth_scroll_merged():
    assert H.count("function _queuePaint()") == 1
    assert "_queuePaint=function" not in H
    assert "const _qGrew=sendQueue.length>_qPrev;" in H
    assert 'if(_qGrew&&!bar.hidden)bar.scrollIntoView({block:"nearest"})' in H


def test_every_route_highlights_something():
    # Phone tab bar: direct routes highlight themselves, every other
    # route highlights More (browser/developer/toolkit/charts/game
    # highlighted nothing before). Sidebar: exact, search parent chat.
    assert 'const NAV_PARENT={search:"chat",home:"office"};' in H
    assert 'more.classList.toggle("active",!["landing","chat","search","tasks"].includes(name))' in H
    pages = {x.strip() for x in re.search(r"const PAGES=\{([^}]+)\}", H).group(1).replace(":1", "").split(",")}
    sidebar = set(re.findall(r'#sidebar|data-page="(\w+)"', H)) | set(
        re.findall(r'class="navbtn" data-page="(\w+)"', H))
    tab = set(re.findall(r'class="tabbtn" data-tab="(\w+)"', H))
    for route in pages:
        assert route in sidebar or route in tab or route in ("search", "home"), route


def test_every_route_has_a_title():
    pages = {x.strip() for x in re.search(r"const PAGES=\{([^}]+)\}", H).group(1).replace(":1", "").split(",")}
    titles = re.search(r"const PAGE_TITLES=\{([^}]+)\}", H).group(1)
    for route in pages:
        assert re.search(rf"(^|,)\s*{route}:", titles), route


def test_single_route_listeners():
    assert H.count('addEventListener("hashchange"') == 1
    assert H.count('addEventListener("popstate"') == 1
    assert H.count("function paintNav(name)") == 1
