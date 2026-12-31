import os
import sys

sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_HOME","/tmp/devon-test-home-accounts.json")
try:
    import pytest
except ImportError:  # fix131: standalone census import;
    # the fix26 aggregator stub registers fixtures and still
    # runs these tests (EXPECTED_FAIL empty there)
    import importlib.util as _ilu131
    _spec131 = _ilu131.spec_from_file_location(
        "test_pytest_style_fix26",
        os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "test_pytest_style_fix26.py"))
    _agg131 = _ilu131.module_from_spec(_spec131)
    sys.modules.setdefault("test_pytest_style_fix26", _agg131)
    _spec131.loader.exec_module(_agg131)
    pytest = sys.modules["pytest"]

import app


@pytest.fixture(autouse=True)
def home(tmp_path,monkeypatch):
    monkeypatch.setattr(app,"HOME_FILE",str(tmp_path/"home.json"))
    monkeypatch.setattr(app,"brain_gateway",lambda:"")
    yield

def test_register_login_logout_and_isolation():
    a=app.auth_action("register","Ada_Lovelace","correct horse battery","")
    assert a["ok"] and a["username"]=="Ada_Lovelace" and a["session"].startswith("auth.")
    assert a["state"]["account"]=="Ada_Lovelace"
    with pytest.raises(ValueError): app.auth_action("register","ada_lovelace","another password","")
    with pytest.raises(ValueError): app.auth_action("login","Ada_Lovelace","wrong password","")
    b=app.auth_action("login","ada_lovelace","correct horse battery","")
    assert b["ok"] and b["session"]!=a["session"]
    app.chat("remember that my codeword is snowglobe",b["session"])
    c=app.auth_action("register","grace","grace password 1","")
    assert "snowglobe" not in str(app.personal_state(c["session"]))
    assert "snowglobe" in str(app.personal_state(b["session"]))
    app.auth_action("logout","","",b["session"])
    assert app.personal_state(b["session"])["account"] is None

def test_multi_chat_management_per_account():
    a=app.auth_action("register","multi","multi password 1","")
    s=a["session"]; first=a["state"]["active_chat"]
    app.chat("remember that alpha lives here",s,"","",first)
    st=app.chats_action("new",s,"","","")
    second=st["active_chat"]; assert second!=first and st["chat"]==[]
    app.chat("remember that beta lives here",s,"","",second)
    st=app.personal_state(s,"",first)
    assert any("alpha" in c["you"] for c in st["chat"])
    assert not any("beta" in c["you"] for c in st["chat"])
    assert len(st["chats"])==2
    st=app.chats_action("rename",s,"",second,"Beta thread")
    assert any(c["title"]=="Beta thread" for c in st["chats"])
    st=app.chats_action("delete",s,"",second,"")
    assert len(st["chats"])==1 and st["active_chat"]==first
    # another account cannot see or delete these chats
    o=app.auth_action("register","other","other password 1","")
    assert app.personal_state(o["session"])["chats"][0]["id"]!=first
    with pytest.raises(ValueError): app.chats_action("delete",o["session"],"",first,"")

def test_guest_home_migrates_on_register():
    g=app.personal_state("")
    app.chat("remember that guest fact travels",g["session"])
    a=app.auth_action("register","traveler","traveler pass 1",g["session"])
    assert "guest fact travels" in str(a["state"])

def test_ui_autoscroll_chatside_account():
    for needle in ["showPage","chatside","New chat","Create account",
                   "Log in","/api/auth","/api/chats","activeChat"]:
        assert needle in app.HTML, needle
