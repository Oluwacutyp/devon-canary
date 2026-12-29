"""Design-system slice guards: tokens + nav/composer/door/toast/mobile rules
must stay in the served page. Static read only (app.py import is heavy)."""
import pathlib

APP = pathlib.Path(__file__).resolve().parents[1] / "app.py"
SRC = APP.read_text(encoding="utf-8", errors="ignore")


def test_design_system_marker_and_type_scale():
    assert "devon-design-system-v1" in SRC
    for token in ("--font-ui", "--font-display", "--text-base", "--text-hero",
                  "--space-4", "--radius-lg", "--shadow-md", "--ease"):
        assert token in SRC, token


def test_nav_active_focus_and_mobile_tabbar():
    for rule in (".navbtn.active", ":focus-visible", "#tabbar", ".tabbtn.active",
                 "@media(max-width:760px)", "env(safe-area-inset-bottom)"):
        assert rule in SRC, rule


def test_composer_bubbles_doors_toast_skeleton():
    for rule in ("#q:focus", "#send", ".msg.you", ".door:hover", "#toast",
                 "devon-shimmer", "prefers-reduced-motion"):
        assert rule in SRC, rule


def test_light_and_dark_tokens():
    assert "body.light{" in SRC.replace(" ", "")
    assert "--bg:#14101f" in SRC and "--bg:#f7f5fc" in SRC
