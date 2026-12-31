"""Owner 09:08 DX + DI: developer surface + design/data intelligence.
Everything functional: keys actually authenticate, webhooks actually
deliver signed, docs generated from live registry, traces/insights from
real home data, design tokens are the live CSS variables."""
import json, os, pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ["DEVON_MOCK"] = "1"
import app

SRC = pathlib.Path(app.__file__).read_text()

def fresh():
    app.HOME_FILE = os.environ["DEVON_HOME"]
    for f in (app.HOME_FILE, app.HOME_FILE + ".bak"):
        if os.path.exists(f): os.remove(f)
    return app.personal_state("")["session"]

def test_api_key_lifecycle_authenticates_and_revokes():
    sid = fresh()
    out = app.dev_action("create_key", session=sid, name="ci")
    key = out["api_key"]
    assert key.startswith("dvk_") and out["key"]["prefix"] in key
    # raw key never stored / never listed again
    assert key not in pathlib.Path(os.environ["DEVON_HOME"]).read_text()
    listed = app.dev_action("list_keys", session=sid)
    assert key not in json.dumps(listed) and listed["keys"][0]["name"] == "ci"
    # key authenticates the public API as this user
    who = app.dev_api_call(key, "whoami")
    assert who["ok"] and who["scope"] == "guest"
    app.dev_action("create_task", session=sid, text="via ui") if False else None
    made = app.dev_api_call(key, "tasks.add", {"text": "from api key"})
    assert made["ok"]
    st = app.personal_state(sid)
    assert any(t["text"] == "from api key" for t in st["tasks"])
    # wrong / revoked keys refused
    assert app.dev_api_call("dvk_wrong", "whoami")["ok"] is False
    app.dev_action("revoke_key", session=sid, key_id=out["key"]["id"])
    assert app.dev_api_call(key, "whoami")["ok"] is False

def test_api_key_scopes_enforced():
    sid = fresh()
    key = app.dev_action("create_key", session=sid, name="ro",
                         scopes=["read"])["api_key"]
    assert app.dev_api_call(key, "state")["ok"]
    denied = app.dev_api_call(key, "tasks.add", {"text": "x"})
    assert denied["ok"] is False and "scope" in denied["error"]

def test_webhook_signed_delivery_and_log():
    sid = fresh()
    sent = []
    app._webhook_sender = lambda url, body, headers: sent.append((url, body, headers)) or 200
    try:
        out = app.dev_action("create_webhook", session=sid,
                             url="https://example.com/hook",
                             events=["task.created"])
        assert out["webhook"]["secret_hint"]
        assert "secret" not in json.dumps(out["webhook"]).replace("secret_hint", "")
        r = app.dev_action("test_webhook", session=sid,
                           webhook_id=out["webhook"]["id"])
        assert r["deliveries"][0]["status"] == 200 and sent
        url, body, headers = sent[0]
        # signature verifies against stored secret
        home = app.load_home()
        scope = app.scope_of(sid, "")[0]
        secret = home["scopes"][scope]["webhooks"][0]["secret"]
        import hashlib, hmac
        expect = "sha256=" + hmac.new(secret.encode(), body.encode(),
                                      hashlib.sha256).hexdigest()
        assert headers["x-devon-signature"] == expect
        assert json.loads(body)["event"] == "webhook.test"
        # real event fires on task creation through API key
        key = app.dev_action("create_key", session=sid, name="k")["api_key"]
        app.dev_api_call(key, "tasks.add", {"text": "hook me"})
        assert any(json.loads(b)["event"] == "task.created" for _, b, _ in sent)
        log = app.dev_action("deliveries", session=sid)["deliveries"]
        assert len(log) >= 2 and all("status" in d for d in log)
    finally:
        app._webhook_sender = None
    # SSRF: private webhook refused
    try:
        app.dev_action("create_webhook", session=sid,
                       url="http://127.0.0.1/hook", events=["task.created"])
        raise AssertionError("private webhook accepted")
    except ValueError:
        pass

def test_docs_generated_from_live_registry():
    sid = fresh()
    docs = app.dev_action("docs", session=sid)
    names = {t["name"] for t in docs["tools"]}
    assert {"calc", "weather", "memory", "tasks.add"} <= names
    assert all(t["desc"] for t in docs["tools"])
    eps = {e["path"] for e in docs["endpoints"]}
    assert "/api/v1/call" in eps and "/api/dev" in eps and "/api/chat" in eps
    assert "curl" in docs["snippets"] and "python" in docs["snippets"]
    assert "javascript" in docs["snippets"]
    assert "dvk_" in docs["snippets"]["curl"]
    # born tool appears in docs (live registry, not static list)
    home = app.load_home(); scope = app.scope_of(sid, "")[0]
    me = home["scopes"].setdefault(scope, app._blank())
    me["born_tools"] = {"double": {"purpose": "double a number",
                                   "code": "def solve(x):\n return x*2"}}
    app.save_home(home)
    docs2 = app.dev_action("docs", session=sid)
    assert "double" in {b["name"] for b in docs2["born_tools"]}

def test_traces_and_insights_from_real_data():
    sid = fresh()
    key = app.dev_action("create_key", session=sid, name="k")["api_key"]
    app.dev_api_call(key, "tasks.add", {"text": "trace me"})
    app.dev_api_call(key, "calc", {"expr": "2+3"})
    app.dev_api_call("dvk_bad", "calc", {"expr": "1"})
    traces = app.dev_action("traces", session=sid)["traces"]
    assert len(traces) >= 2
    assert all({"t", "kind", "ok", "ms"} <= set(t) for t in traces)
    ins = app.dev_action("insights", session=sid)["insights"]
    assert ins["usage"]["api_calls"] >= 2
    assert ins["tasks"]["open"] >= 1
    assert "memory_graph" in ins and "nodes" in ins["memory_graph"]
    assert ins["errors"]["total"] >= 0

def test_design_tokens_are_live_css_and_components():
    sid = fresh()
    d = app.dev_action("design", session=sid)["design"]
    assert d["tokens"]["--vio"] == "#8b5cf6"
    assert "--vio:#8b5cf6" in SRC.replace(" ", "")
    assert {c["name"] for c in d["components"]} >= {"button", "card", "chip", "navbtn"}
    assert d["a11y"]["focus_visible"] is True
    assert d["a11y"]["reduced_motion"] is True
    assert "ar" in d["i18n"]["rtl_languages"]

def test_ui_page_wired_and_health_marker():
    for marker in ('data-page="developer"', 'id="page-developer"',
                   'id="devout"', "developer:1", "renderDev",
                   '"/api/dev"', "dx_di"):
        _h = app._html(); _h = _h[0] if isinstance(_h, tuple) else _h
        assert marker in SRC or marker in _h, marker  # fix109 rendered
    # error boundary + telemetry honest, opt-in
    assert "window.addEventListener(\"error\"" in SRC
    assert "devon-telemetry" in SRC
    # skip link for keyboard users
    assert 'class="skiplink"' in SRC and 'href="#page-chat"' in SRC or \
           'href="#main"' in SRC
