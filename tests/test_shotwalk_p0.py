"""Screenshot-walk P0 guards: aurora/midnight contrast, activity local time,
sidebar nested buttons/clip/badge, chips/toast overflow, doors equal height,
settings duplicate theme options, typography/tofu. Static shell read."""
import pathlib
SRC = pathlib.Path(__file__).resolve().parents[1].joinpath("app.py").read_text()

# real22: negative pins must check served shell/SW, not raw app.py
# (real13 factoring can hide a forbidden string from raw source).
try:
 import ast as _ast22,re as _re22
 _t22=_ast22.parse(SRC);_k22=[n for n in _t22.body if (isinstance(n,_ast22.FunctionDef) and n.name=='_cap13e') or (isinstance(n,_ast22.Assign) and isinstance(n.targets[0],_ast22.Name) and (n.targets[0].id in ('SW_JS','_HTML_SHELL','_CAP16','_CAP17','_N','_F','_T') or _re22.match(r'_CAP13_\d+$',n.targets[0].id)))]
 _ns22={};exec(compile(_ast22.Module(body=_k22,type_ignores=[]),'app','exec'),_ns22);SERVED=_ns22.get('_HTML_SHELL','')+'\n'+_ns22.get('SW_JS','')
except Exception:
 SERVED=SRC
CSS = SRC.split("shotwalk-p0-v1")[1].split("</style>")[0]

def test_aurora_first_load_not_white_on_white():
    assert 'class="light aurora-theme"' in SRC
    assert "body.light.aurora-theme{--bg:#f7f5fc" in CSS
    assert "body.light .door span,body.light .door b{color:var(--ink)}" in CSS
    assert "#0369a1,#6d28d9,#be185d" in CSS  # grad stops dark enough on light

def test_midnight_vars_and_cta_chat_contrast():
    assert "body.midnight{--bg:#241243;--bg-raise:#2e1a52" in CSS
    assert "--ink:#f8f5ff" in CSS
    assert "linear-gradient(135deg,#6d28d9,#be185d)" in CSS
    assert "body.midnight .msg.devon{" in CSS and "body.midnight .msg.you{background:#6d28d9" in CSS

def test_activity_local_time_structured_no_truncate():
    assert "actrow" in SRC and "toLocaleString" in SRC
    assert "esc2(a.t)+'</span> <b>'" not in SERVED  # raw UTC inline gone
    assert "#activitylist .actrow{display:grid" in CSS
    assert "overflow-wrap:anywhere" in CSS

def test_sidebar_no_nested_buttons_scroll_clip_badge():
    assert 'role="button" aria-label="Open chat' not in SERVED
    assert 'class="ttbtn"' in SRC
    assert "#sidebar .navscroll{flex:1 1 auto;min-height:0;overflow-y:auto;overflow-x:hidden" in CSS
    assert ".navbadge{flex:0 0 auto;margin-left:auto}" in CSS
    assert "body.rail .navbadge{position:absolute" in CSS

def test_chips_wrap_and_toast_never_blocks():
    assert ".chips{display:flex;flex-wrap:wrap;overflow:visible" in CSS
    assert "#toast{pointer-events:none" in CSS
    assert "#toast.show.clickable{pointer-events:auto}" in CSS
    assert 'el.classList.add("clickable")' in SRC

def test_doors_equal_height():
    assert ".doors{align-items:stretch;grid-auto-rows:1fr" in CSS
    assert ".door{height:100%;display:flex;flex-direction:column" in CSS
    assert ".door em{margin-top:auto" in CSS

def test_settings_theme_options_deduped_and_sig_guard():
    assert '"aurora light (default)"' not in SERVED
    assert '[["aurora","aurora light"],["midnight","midnight violet"]]' in SRC
    assert "el.dataset.sig===_sig" in SRC

def test_typography_emoji_no_tofu_chrome():
    assert '"Noto Color Emoji"' in CSS
    assert "⇤" not in SERVED and "⌕" not in SERVED and "🗄" not in SERVED
    assert ".arc button{max-width:100%;overflow-wrap:anywhere" in CSS
