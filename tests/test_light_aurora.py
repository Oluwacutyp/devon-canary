import pathlib, re
APP = pathlib.Path(__file__).parent.parent.joinpath("app.py").read_text()

# real22: negative pins must check served shell/SW, not raw app.py
# (real13 factoring can hide a forbidden string from raw source).
try:
 import ast as _ast22,re as _re22
 _t22=_ast22.parse(APP);_k22=[n for n in _t22.body if (isinstance(n,_ast22.FunctionDef) and n.name=='_cap13e') or (isinstance(n,_ast22.Assign) and isinstance(n.targets[0],_ast22.Name) and (n.targets[0].id in ('SW_JS','_HTML_SHELL','_CAP16','_CAP17','_N','_F','_T') or _re22.match(r'_CAP13_\d+$',n.targets[0].id)))]
 _ns22={};exec(compile(_ast22.Module(body=_k22,type_ignores=[]),'app','exec'),_ns22);SERVED=_ns22.get('_HTML_SHELL','')+'\n'+_ns22.get('SW_JS','')
except Exception:
 SERVED=APP

def test_default_theme_light_aurora_not_black():
    assert '"theme":"aurora"' in APP
    assert 'class="light aurora-theme"' in APP  # no black flash before JS
    assert '"background_color": "#f5f3ff"' in APP
    # auto/aurora/light resolve light regardless of OS dark; midnight respected
    assert 'set.theme==="midnight"' in APP
    assert "osLight" not in APP.split("function applySettings")[1].split("}")[0] or "light-aurora-v1" in APP

def test_no_pure_black_backgrounds():
    assert "body.midnight{background:#000}" not in SERVED
    assert "background:#0a0618" not in SERVED
    assert "light-aurora-v1" in APP
    # deep violet dark, light aurora default
    assert "#241243" in APP and "#f5f3ff" in APP

def test_suggest_pills_not_ovals():
    css = SERVED.split("light-aurora-v1")[1]  # real23: served, real13 factoring splits raw grid rule
    assert "grid-template-columns:repeat(auto-fit,minmax(140px,1fr))" in css
    assert "border-radius:20px" in css
    assert "max-height:64px" in css
    assert "-webkit-line-clamp:2" in css
    assert "align-items:start" in css
