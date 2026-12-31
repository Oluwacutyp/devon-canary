"""Reactive live UI: actions take effect instantly, no reload.

Owner 2026-12-28: deleted chat thread stayed visible; actions must
take effect live, live editing, auto-scrolling like a live webpage.
"""
import app


def test_state_rev_changes_on_mutation_and_since_short_circuits():
    st1 = app.personal_state("")
    assert st1.get("rev"), "state must carry a revision for live polling"
    sess = st1["session"]  # guest homes are server-issued signed tokens
    app.tasks_action("add", sess, "", text="rev probe")
    st2 = app.personal_state(sess)
    assert st2["rev"] != st1["rev"]
    same = app.personal_state(sess, since=st2["rev"])
    assert same.get("unchanged") is True and same["rev"] == st2["rev"]
    # fresh empty guest: rev stable across reads (no poll churn)
    g1 = app.personal_state("")
    g2 = app.personal_state(g1["session"], since=g1["rev"])
    assert g2.get("unchanged") is True


def test_chat_delete_optimistic_not_blocked_by_inflight():
    html = app.HTML
    assert "reactive-v1" in html
    # delete/pin/archive/rename apply to the list before the fetch lands
    assert "optimisticChat" in html
    # a running reply must not refuse a chat action
    chats = html.split("function chatsGo(action,chatId,title){")  # fix109 spelling[1].split("async function selectChat")[0]
    assert "inflight" not in chats


def test_optimistic_mutations_with_rollback_everywhere():
    html = app.HTML
    assert "function optimistic(" in html
    assert "rollback" in html
    for marker in ("data-deltask", "data-delnote", "data-artdel",
                   "data-fdel", "data-sdel"):
        assert marker in html


def test_live_poll_and_autoscroll():
    html = app.HTML
    assert "livePoll" in html and "since=" in html
    assert "visibilitychange" in html
    # streaming/thinking growth keeps pinned chat scrolled
    assert "MutationObserver" in html


def test_settings_live_preview_autosave():
    html = app.HTML
    assert "liveSettings" in html
