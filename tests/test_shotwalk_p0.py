"""Screenshot-walk P0 guards: aurora/midnight contrast, activity local time,
sidebar nested buttons/clip/badge, chips/toast overflow, doors equal height,
settings duplicate theme options, typography/tofu. Static shell read."""
import pathlib
SRC = pathlib.Path(__file__).resolve().parents[1].joinpath("app.py").read_text()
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
    assert "esc2(a.t)+'</span> <b>'" not in SRC  # raw UTC inline gone
    assert "#activitylist .actrow{display:grid" in CSS
    assert "overflow-wrap:anywhere" in CSS

def test_sidebar_no_nested_buttons_scroll_clip_badge():
    assert 'role="button" aria-label="Open chat' not in SRC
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
    assert '"aurora light (default)"' not in SRC
    assert '[["aurora","aurora light"],["midnight","midnight violet"]]' in SRC
    assert "el.dataset.sig===_sig" in SRC

def test_typography_emoji_no_tofu_chrome():
    assert '"Noto Color Emoji"' in CSS
    assert "⇤" not in SRC and "⌕" not in SRC and "🗄" not in SRC
    assert ".arc button{max-width:100%;overflow-wrap:anywhere" in CSS
