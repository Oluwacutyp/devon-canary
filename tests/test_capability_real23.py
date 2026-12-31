"""Capability-real23: the 4 pre-existing plain-function failures named
by real22 (ui-forms dev-stats + rowbtns, chatux draft-cleared, light
suggest-pills) were stale raw-source pins: real13 _cap13e factoring
splits those exact strings across _CAP13 constants in raw app.py,
while the served shell carries them intact. Guard: each formerly
failing pin resolves in served shell+SW, and the three test files
check SERVED for them (not raw), so the class cannot silently return.
"""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = (ROOT / "app.py").read_text()
try:
    import ast as _ast, re as _re
    _t = _ast.parse(SRC)
    _k = [n for n in _t.body if (isinstance(n, _ast.FunctionDef) and n.name == "_cap13e")
          or (isinstance(n, _ast.Assign) and isinstance(n.targets[0], _ast.Name)
              and (n.targets[0].id in ("SW_JS", "_HTML_SHELL", "_CAP16", "_CAP17", "_N", "_F", "_T")
                   or _re.match(r"_CAP13_\d+$", n.targets[0].id)))]
    _ns = {}
    exec(compile(_ast.Module(body=_k, type_ignores=[]), "app", "exec"), _ns)
    SERVED = _ns.get("_HTML_SHELL", "") + "\n" + _ns.get("SW_JS", "")
except Exception:
    SERVED = SRC

PINS = [
    ".setgrid{grid-template-columns:repeat(auto-fit,minmax(min(100%,156px),1fr))",
    ".devgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:8px",
    'localStorage.removeItem("devon-draft-typed-"+_tabId)',
    "grid-template-columns:repeat(auto-fit,minmax(140px,1fr))",
]


def test_formerly_failing_pins_present_served():
    for pin in PINS:
        assert pin in SERVED, pin


def test_files_check_served_not_raw_for_these():
    ui = (ROOT / "tests/test_ui_forms_gradients.py").read_text()
    assert 'i = SERVED.index("forms-gradients-v1")' in ui
    chat = (ROOT / "tests/test_chatux_p0.py").read_text()
    assert "in SERVED" in chat.split("def test_draft_cleared")[1]
    light = (ROOT / "tests/test_light_aurora.py").read_text()
    assert 'css = SERVED.split("light-aurora-v1")[1]' in light
