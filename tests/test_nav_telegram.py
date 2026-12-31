"""Owner 09:01: ChatGPT-seamless navigation standard to beat + per-user
Telegram bot connection (own BotFather token, talk to own Devon)."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_HOME", "/tmp/devon-test-home-navtg.json")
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

SRC = open(os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "app.py")).read()

class FakeTG:
    def __init__(self):
        self.calls = []
        self.bots = {}  # token -> username
    def __call__(self, token, method, payload=None):
        self.calls.append((token, method, payload or {}))
        if token not in self.bots:
            raise ValueError("telegram refused: Unauthorized")
        if method == "getMe":
            return {"id": int(token.split(":")[0]), "is_bot": True,
                    "username": self.bots[token], "first_name": "Devon"}
        if method == "setWebhook":
            return True
        if method == "deleteWebhook":
            return True
        if method == "sendMessage":
            return {"message_id": len(self.calls)}
        if method == "sendChatAction":
            return True
        raise AssertionError(method)

@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "HOME_FILE", str(tmp_path / "home.json"))
    monkeypatch.setattr(app, "brain_gateway", lambda: "")
    fake = FakeTG()
    monkeypatch.setattr(app, "_tg_api", fake)
    monkeypatch.setenv("DEVON_PUBLIC_URL", "https://devon-canary-camdj.sprites.app")
    yield fake

def _user(name):
    return app.auth_action("register", name, name + " password 1", "")["session"]

TOK_A = "111111" + ":" + "FAKEtest" * 5  # fake fixture, built dynamically: no secret-shaped literal in repo
TOK_B = "222222" + ":" + "FAKEtest" * 5

def test_connect_validates_encrypts_masks_and_sets_webhook(home):
    home.bots[TOK_A] = "ada_devon_bot"
    s = _user("ada")
    out = app.telegram_action("connect", s, "", TOK_A)
    assert out["ok"] and out["telegram"]["connected"]
    assert out["telegram"]["bot_username"] == "ada_devon_bot"
    assert TOK_A not in json.dumps(out)
    assert out["telegram"]["token_masked"].endswith(TOK_A[-4:])
    raw = open(app.HOME_FILE).read()
    assert TOK_A not in raw  # encrypted at rest, never plaintext
    hook = [c for c in home.calls if c[1] == "setWebhook"][0]
    assert hook[2]["url"].startswith(
        "https://devon-canary-camdj.sprites.app/api/telegram/webhook/")
    assert hook[2]["secret_token"]
    assert hook[2]["secret_token"] not in raw  # only its hash stored
    # state surface never leaks token either
    assert TOK_A not in json.dumps(app.personal_state(s))
    assert app.personal_state(s)["telegram"]["bot_username"] == "ada_devon_bot"

def test_bad_token_refused_and_guest_refused(home):
    s = _user("bea")
    with pytest.raises(ValueError):
        app.telegram_action("connect", s, "", "999999" + ":" + "BADfake" * 5)
    with pytest.raises(ValueError):
        app.telegram_action("connect", s, "", "not-a-token")
    home.bots[TOK_A] = "guest_bot"
    with pytest.raises(ValueError):  # guests: account required, named
        app.telegram_action("connect", "", "", TOK_A)

def test_link_code_binds_only_owner_and_routes_to_own_home(home):
    home.bots[TOK_A] = "ada_devon_bot"; home.bots[TOK_B] = "bob_devon_bot"
    sa, sb = _user("ada2"), _user("bob2")
    app.chat("remember that my codeword is snowglobe", sa)
    app.chat("remember that my codeword is emberfox", sb)
    oa = app.telegram_action("connect", sa, "", TOK_A)
    app.telegram_action("connect", sb, "", TOK_B)
    code = oa["telegram"]["link_code"]
    assert code and len(code) >= 8
    bot_a = oa["telegram"]["bot_id"]
    # stranger without code cannot talk to Ada's Devon
    r = app.telegram_webhook(bot_a, _secret_for(home, TOK_A), _upd(9001, "what do you know about me?"))
    assert "snowglobe" not in json.dumps(home.calls)
    # wrong code refused, right code binds this telegram user
    app.telegram_webhook(bot_a, _secret_for(home, TOK_A), _upd(9001, "/start WRONGCODE1"))
    app.telegram_webhook(bot_a, _secret_for(home, TOK_A), _upd(9001, "/start " + code))
    sent_before = len([c for c in home.calls if c[1] == "sendMessage"])
    app.telegram_webhook(bot_a, _secret_for(home, TOK_A), _upd(9001, "what do you know about me?"))
    sent = [c for c in home.calls if c[1] == "sendMessage"]
    assert len(sent) > sent_before
    assert "snowglobe" in sent[-1][2]["text"]
    assert "emberfox" not in sent[-1][2]["text"]  # isolation
    assert sent[-1][0] == TOK_A and sent[-1][2]["chat_id"] == 9001
    # a different telegram user is still locked out after binding
    app.telegram_webhook(bot_a, _secret_for(home, TOK_A), _upd(7777, "what do you know about me?"))
    last = [c for c in home.calls if c[1] == "sendMessage"][-1]
    assert "snowglobe" not in last[2]["text"]

def test_webhook_secret_required_and_disconnect_revokes(home):
    home.bots[TOK_A] = "ada_devon_bot"
    s = _user("ada3")
    o = app.telegram_action("connect", s, "", TOK_A)
    bot = o["telegram"]["bot_id"]
    with pytest.raises(ValueError):
        app.telegram_webhook(bot, "wrong-secret", _upd(1, "hi"))
    out = app.telegram_action("disconnect", s)
    assert not out["telegram"]["connected"]
    assert any(c[1] == "deleteWebhook" for c in home.calls)
    assert TOK_A not in open(app.HOME_FILE).read()
    with pytest.raises(ValueError):
        app.telegram_webhook(bot, _secret_for(home, TOK_A), _upd(1, "hi"))

def test_same_bot_cannot_be_claimed_by_two_accounts(home):
    home.bots[TOK_A] = "shared_bot"
    sa, sb = _user("ada4"), _user("bob4")
    app.telegram_action("connect", sa, "", TOK_A)
    with pytest.raises(ValueError):
        app.telegram_action("connect", sb, "", TOK_A)

def test_rate_limit_per_telegram_user(home):
    home.bots[TOK_A] = "ada_devon_bot"
    s = _user("ada5")
    o = app.telegram_action("connect", s, "", TOK_A)
    bot, sec = o["telegram"]["bot_id"], _secret_for(home, TOK_A)
    app.telegram_webhook(bot, sec, _upd(5, "/start " + o["telegram"]["link_code"]))
    for i in range(25):
        app.telegram_webhook(bot, sec, _upd(5, "daily"))
    texts = [c[2]["text"] for c in home.calls if c[1] == "sendMessage"]
    assert any("slow" in t.lower() or "rate" in t.lower() for t in texts)

def _upd(uid, text):
    return {"update_id": uid, "message": {"message_id": uid,
            "from": {"id": uid, "first_name": "T"},
            "chat": {"id": uid, "type": "private"}, "text": text}}

def _secret_for(fake, token):
    # captured from the setWebhook call; storage holds only its hash
    return [c for c in fake.calls if c[1] == "setWebhook" and c[0] == token][-1][2]["secret_token"]

# --- navigation seams (static, probe proves behaviour) ---
def test_nav_seams_present():
    assert "nav-seamless-v1" in SRC
    assert "#/chat/" in SRC                    # chat deep links
    assert "scrollRestore" in SRC or "pageScroll" in SRC
    assert "history.back" in SRC               # back = real back
    assert "data-boot" in SRC                  # no landing flash on deep link
    assert "Ctrl+Shift+O" in SRC or "shiftKey" in SRC  # new-chat shortcut
    assert "touchstart" in SRC                 # edge-swipe drawer gesture
    assert "telegram" in SRC.lower()
    assert "/api/telegram" in SRC
    assert "BotFather" in SRC
