"""Owner 08:49 screenshot: chat still crowdy, grid taking way more space,
button text invisible dark-on-dark. Compact inline chips, one-row composer,
explicit contrast both themes."""
import pathlib, re
APP = pathlib.Path(__file__).resolve().parent.parent / "app.py"
SRC = APP.read_text()

def block():
    i = SRC.index("compact-chat-v1")
    return SRC[i:SRC.index("</style>", i)]

def test_suggests_inline_wrap_not_full_width_bars():
    b = block()
    assert ".suggests{display:flex;flex-direction:row;flex-wrap:wrap" in b
    assert ".suggest{width:auto" in b and "min-height:40px" in b
    assert "flex-direction:column;gap:8px;align-self:flex-start;width:min(86%" not in b

def test_chips_one_scroll_row_compact():
    b = block()
    assert ".chips{flex-wrap:nowrap;overflow-x:auto" in b
    assert ".chip{flex:0 0 auto;min-height:40px" in b

def test_composer_single_row_icons():
    b = block()
    assert ".bar{flex-wrap:nowrap;align-items:flex-end;gap:6px}" in b
    assert ".vbtn{min-width:40px;min-height:40px;width:40px;height:40px;padding:0" in b
    assert "#q{flex:1 1 auto;min-width:64px;min-height:40px;height:40px;max-height:120px" in b
    assert 'placeholder="Message…"' in SRC

def test_contrast_explicit_both_themes():
    b = block()
    for sel in (".smallbtn", ".mini", ".chip", ".suggest", "details.think summary"):
        assert sel in b, sel
    assert "color:#f5f3ff" in b          # dark theme readable
    assert "body.light .smallbtn" in b and "body.light .suggest" in b
    assert "body.light details.think summary" in b
    assert "color:#312e81" in b          # light theme readable

def test_header_and_message_actions_compact():
    b = block()
    assert ".chathead{flex-wrap:nowrap;gap:6px;margin-bottom:6px}" in b
    assert ".mini{min-height:40px;padding:5px 10px" in b
    assert "density" in SRC and "compact-chat-v1" in SRC
