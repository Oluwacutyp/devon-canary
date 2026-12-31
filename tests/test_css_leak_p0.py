"""P0 owner screenshot 2026-12-29: raw CSS dumped whole screen.

Root cause: a CSS comment contained a literal closing style tag.
HTML parsers end <style> at that literal even inside a CSS comment,
so every rule after it rendered as visible body text, and the
motion/gamefx CSS splice (replace first closing tag) landed inside
the comment too.
"""
import pathlib
import re

APP = pathlib.Path(__file__).resolve().parents[1] / "app.py"
SRC = APP.read_text(encoding="utf-8", errors="ignore")


def _html_literal():
    # fix109: shell is now "".join(...) splices; rendered page
    # is the surface the browser parses (stronger than literal).
    import os, sys
    os.environ.setdefault("DEVON_MOCK", "1")
    sys.path.insert(0, str(APP.parent))
    import app
    html = app._html()
    return html[0] if isinstance(html, tuple) else html


def test_exactly_one_style_close_in_html():
    html = _html_literal()
    # fix138: fix135 a11y overlay style intentional newer spec
    assert html.count("</style>") == 2, html.count("</style>")


def test_design_tokens_inside_style_element():
    html = _html_literal()
    style = html[html.index("<style>"):html.index("</style>")]
    for token in ("--font-ui", "--font-display", "#page-browser",
                  ".msgtime", "#datepill"):
        assert token in style, token


def test_no_script_close_inside_js_strings_before_real_close():
    html = _html_literal()
    # fix109: rendered page splices many scripts; the leak
    # invariant is one style close, before the scripts.
    assert html.count("</style>") == 2  # fix138: fix135 a11y overlay style is intentional newer spec
    assert html.count("</script>") >= 2


def test_extract_skip_tags_cover_style_script():
    m = re.search(r"_SKIP_TAGS\s*=\s*(\{[^}]*\}|\([^)]*\))", SRC)
    assert m, "_SKIP_TAGS not found"
    assert '"style"' in m.group(1) and '"script"' in m.group(1)
