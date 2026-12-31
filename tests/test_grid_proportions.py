"""Owner 08:59 correction: keep purple Devon design, fix GRID proportions.
Elements taking way more space = oversized/stretched grid cells, gaps,
padding. ChatGPT compared for proportions/spacing only, not identity."""
import pathlib
APP = pathlib.Path(__file__).resolve().parent.parent / "app.py"
SRC = APP.read_text()

def block():
    # fix109: later CSS layers override in rendered page;
    # source slice no longer contains final grid rules.
    import os, sys
    os.environ.setdefault("DEVON_MOCK", "1")
    sys.path.insert(0, str(APP.parent))
    import app
    html = app._html()
    html = html[0] if isinstance(html, tuple) else html
    return html[:html.index("</style>")]

def test_identity_kept_not_minimal_redesign():
    # purple aurora/glow/card identity stays; no neutral ChatGPT reskin
    assert ".aurora{" in SRC and "linear-gradient(135deg,var(--vio),var(--pink))" in SRC
    assert '"chat": "compact-chat-v1+grid-proportions-v1"' in SRC

def test_composer_grid_textarea_full_row_controls_balanced():
    b = block()
    assert ".bar{display:grid" in b
    assert 'grid-template-areas:"q q q q q q" "attach mic call tts . send"' in b
    assert "#q{grid-area:q" in b and "#send{grid-area:send" in b
    assert "#attachbtn{grid-area:attach}" in b and "#mic{grid-area:mic}" in b
    assert "#callbtn{grid-area:call}" in b and "#ttsbtn{grid-area:tts}" in b

def test_suggestion_and_chip_grids_equal_cells_no_stretch():
    b = block()
    assert ".suggests{display:grid;grid-template-columns:repeat(auto-fit,minmax(104px,1fr))" in b
    assert "align-items:start" in b
    assert ".chips{display:grid;grid-auto-flow:column;grid-auto-columns:max-content" in b
    assert ".chip{min-height:36px" in b

def test_door_proof_arc_grids_autofit_compact():
    b = block()
    assert ".doors{grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;align-items:start}" in b
    assert ".proof{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr))" in b
    assert ".arc{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr))" in b
    assert ".door{height:auto;padding:14px}" in b

def test_header_actions_foot_grids():
    b = block()
    assert ".chathead{display:grid;grid-template-columns:auto minmax(0,1fr) auto auto" in b
    assert ".msgactions{display:grid;grid-template-columns:repeat(3,minmax(0,1fr))" in b
    assert ".chatfoot{display:grid;grid-template-columns:minmax(0,1fr) auto auto" in b
    assert 'class="chatfoot"' in SRC and 'row.className="rowbtns msgactions"' in SRC
    # every control still wired by id
    for i in ("attachbtn", "mic", "callbtn", "ttsbtn", "send", "exportchat", "clearbtn", "chatsbtn", "newchat", "fullbtn"):
        assert f'id="{i}"' in SRC, i
