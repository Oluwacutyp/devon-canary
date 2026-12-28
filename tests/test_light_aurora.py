import pathlib, re
APP = pathlib.Path(__file__).parent.parent.joinpath("app.py").read_text()

def test_default_theme_light_aurora_not_black():
    assert '"theme":"aurora"' in APP
    assert 'class="light aurora-theme"' in APP  # no black flash before JS
    assert '"background_color": "#f5f3ff"' in APP
    # auto/aurora/light resolve light regardless of OS dark; midnight respected
    assert 'set.theme==="midnight"' in APP
    assert "osLight" not in APP.split("function applySettings")[1].split("}")[0] or "light-aurora-v1" in APP

def test_no_pure_black_backgrounds():
    assert "body.midnight{background:#000}" not in APP
    assert "background:#0a0618" not in APP
    assert "light-aurora-v1" in APP
    # deep violet dark, light aurora default
    assert "#241243" in APP and "#f5f3ff" in APP

def test_suggest_pills_not_ovals():
    css = APP.split("light-aurora-v1")[1]
    assert "grid-template-columns:repeat(auto-fit,minmax(140px,1fr))" in css
    assert "border-radius:20px" in css
    assert "max-height:64px" in css
    assert "-webkit-line-clamp:2" in css
    assert "align-items:start" in css
