#!/usr/bin/env python3
"""Regenerate docs/index.html (GitHub Pages free mirror) from current shell.

Textual splice only: _HTML_SHELL from app.py + motion/gamefx/glassfx
CSS/HTML/JS exactly as app._html_bundle does, plus the existing
data-mirror-shim (sanitized: no session/scope/home ids, no billing
wording). Run after any shell change so the mirror cannot silently
stale. No network, no deploy.
"""
import ast
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def const(path, name):
    src = (ROOT / path).read_text(encoding="utf-8")
    m = re.search(rf"^{name} = r?\"\"\"", src, re.M)
    if not m:
        raise SystemExit(f"{name} not found in {path}")
    end = src.find('"""', m.end())
    return src[m.end():end]


def build():
    shell = const("app.py", "_HTML_SHELL")
    msrc = (ROOT / "motion.py").read_text(encoding="utf-8")
    m = re.search(r"^_ST = (\[.*?^\])", msrc, re.M | re.S)
    styles = [{"id": i, "label": l, "palette": p, "kinetic": k}
              for i, l, p, k in ast.literal_eval(m.group(1))]
    motion_js = const("motion.py", "MOTION_JS").replace(
        "__STYLES__", json.dumps(styles))
    page = (shell
            .replace("</style>",
                     const("motion.py", "MOTION_CSS")
                     + const("gamefx.py", "GAMEFX_CSS")
                     + const("glassfx.py", "GLASSFX_CSS") + "</style>", 1)
            .replace("<h3>🏆 Daily quests</h3>",
                     const("gamefx.py", "GAMEFX_HTML")
                     + "<h3>🏆 Daily quests</h3>", 1)
            .replace("<h3>Gallery</h3>",
                     const("motion.py", "MOTION_HTML")
                     + const("glassfx.py", "GLASSFX_HTML")
                     + "<h3>Gallery</h3>", 1)
            .replace('</script>\n<button class="chip day-chip"',
                     motion_js + const("gamefx.py", "GAMEFX_JS")
                     + const("glassfx.py", "GLASSFX_JS")
                     + '</script>\n<button class="chip day-chip"', 1))
    old = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    i = old.find("<script data-mirror-shim>")
    j = old.find("</script>", i) + len("</script>")
    if i < 0:
        raise SystemExit("mirror shim not found in docs/index.html")
    shim = old[i:j]
    shim = re.sub(r'"session": "[^"]*"', '"session": "mirror-local"', shim)
    shim = re.sub(r'"scope_id": "[^"]*"', '"scope_id": "mirror-guest"', shim)
    shim = re.sub(r'"home_id": "[^"]*"', '"home_id": "mirror-home"', shim)
    shim = re.sub(r'"rev": "[^"]*"', '"rev": "mirror"', shim)
    shim = shim.replace("the Sprite home is billing-blocked, so she is running",
                        "she is running")
    shim = shim.replace("(the Sprite home is billing-blocked)", "(free mirror)")
    shim = shim.replace("billing-blocked", "offline")
    assert "billing" not in shim.lower()
    page = page.replace('href="/manifest.webmanifest"',
                        'href="manifest.webmanifest"')
    page = page.replace('href="/icon.svg"', 'href="icon.svg"')
    page = re.sub(r"<title>[^<]*</title>",
                  "<title>Devon — your personal agent (free mirror)</title>",
                  page, count=1)
    anchor = '</script>\n<meta name="viewport"'
    assert anchor in page
    return page.replace(anchor, "</script>\n" + shim
                        + '\n<meta name="viewport"', 1)


if __name__ == "__main__":
    out = ROOT / "docs" / "index.html"
    page = build()
    if "--check" in sys.argv:
        print("stale" if out.read_text(encoding="utf-8") != page else "fresh")
        raise SystemExit(1 if out.read_text(encoding="utf-8") != page else 0)
    out.write_text(page, encoding="utf-8")
    print(f"wrote {out} {len(page)} chars")
