import re

import app

H = app.HTML


def test_single_selectchat_owner_no_wrappers():
    # mainnav5: base + seamless hash wrapper + draft wrapper -> one owner
    # fix59: mid-reply switch guard lifted (chat-bound job + turn-node capture);
    # per-chat draft, hash sync, scroll pin preserved.
    assert H.count("async function selectChat(id)") == 1
    assert "selectChat=async function" not in H+app.SW_JS
    assert "_selectChatSeamless" not in H+app.SW_JS
    assert "Wait for Devon to finish this reply before switching chats." not in H+app.SW_JS  # fix59 stale pin refreshed
    assert 'const _draftKey=id=>"devon-draft:"+(id||"");' in H
    assert 'localStorage.getItem(_draftKey(id))' in H
    assert 'location.hash!=="#/chat/"+id' in H
    assert "window._routeFromHistory" in H


def test_single_replyping_owner_badge_merged():
    assert H.count("function replyPing(text,chatId)") == 1  # fix59
    assert "replyPing=function" not in H+app.SW_JS
    assert "let _unread=0;" in H
    assert "function _paintUnread()" in H
    assert "_unread++;_paintUnread();" in H
    # badge clears when chat opens; ping never forces navigation
    assert 'if(name==="chat"){_unread=0;_paintUnread()}' in H
    assert 'if(curPage==="chat"&&!document.hidden&&(!chatId||String(chatId)===String(activeChat)))return;' in H  # fix59
    assert "9000" in H  # 9s toast hold preserved


def test_single_queuepaint_owner_growth_scroll_merged():
    assert H.count("function _queuePaint()") == 1
    assert "_queuePaint=function" not in H+app.SW_JS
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


def test_single_add_owner_actions_merged_bcard_kept():
    # mainnav6: base + devon-actions wrapper -> one owner. Wrapper
    # dropped the 7th bcard arg, so browser cards vanished on
    # history replay; actions keep original pre-split text and run
    # after maybeScroll, inflight/error excluded exactly as before.
    assert H.count("function add(text,who,tool,suggestions,thinking,ts,bcard)") == 1
    assert "\nadd=function" not in H+app.SW_JS
    assert "const _add=add;" not in H+app.SW_JS
    assert "const _origText=text;" in H
    assert 'if(who==="devon"&&tool!=="inflight"&&tool!=="error")appendDevonActions(d,_origText);' in H
    assert H.index("maybeScroll(who,gapBefore);") < H.index("appendDevonActions(d,_origText)")
    assert "add(c.devon,\"devon\",null,null,c.thinking,c.ts||c.t,c.browser_card)" in H
    assert "browserCardHtml(bcard)" in H


def test_single_showstatechat_owner_postpaint_merged():
    # mainnav6: repaint + away-marker + boot-scroll wrapper -> one
    # owner; fix59 repaint runs mid-reply with turn-node capture/restore.
    assert H.count("function showStateChat(st,keepScroll,newMsgs)") == 1
    assert "\nshowStateChat=function" not in H+app.SW_JS
    assert "_showStateChatRoute" not in H+app.SW_JS
    assert "_captureTurnNodes()" in H and "_restoreTurnNodes(st)" in H  # fix59 stale pin refreshed
    assert "_chatPostPaint(st)}" in H
    assert H.count("function _chatPostPaint(st)") == 1
    assert "awaymarker" in H
    assert "window._bootRestorePending=true;" in H
    # scroll pin / pill logic preserved
    assert "else pinChat();_restoreTurnNodes(st)}" in H  # fix59
    assert "_pillWas" in H


def test_only_showpage_wrapper_assignment_remains():
    # Every other top-level wrapper consolidated; showPage=function
    # is the single navigation renderer and stays.
    import re as _re
    assigns = _re.findall(r"(?m)^([A-Za-z_$][\w$]*)=(?:async )?function", H)
    assert assigns == ["showPage"], assigns


def test_single_chat_scroll_and_online_listeners():
    # mainnav7: pin/date-pill + route scroll-save were two chat
    # scroll listeners; paint/flush + livePoll were two online
    # listeners; first backbtn onclick was dead (overwritten).
    assert H.count('chatEl.addEventListener("scroll"') == 1
    assert "pageScroll.chatChat=chatEl.scrollTop" in H
    assert "paintDatePill()" in H
    assert H.count('addEventListener("online"') == 1
    assert "paintOffline();flushOutboxPage();livePoll()" in H
    assert H.count('getElementById("backbtn").onclick') == 1
    assert "_routeDepth>0)history.back()" in H
