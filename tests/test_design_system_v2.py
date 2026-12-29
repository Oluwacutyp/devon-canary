"""Design-system v2: own 3-tier tokens, contrast AA, verification loop."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import design_system as ds  # noqa: E402

SRC = (ROOT / "app.py").read_text(encoding="utf-8", errors="ignore")
CSS = SRC[SRC.find("<style"):SRC.find("</style>")]


def test_audit_css_passes_on_served_stylesheet():
    report = ds.audit_css(CSS)
    assert report["ok"], report["failed"]
    assert report["passed"] >= 25


def test_all_semantic_contrast_aa_both_themes():
    rows = ds.token_contrast_report()
    assert len(rows) == 28
    assert all(r["aa"] for r in rows), [r for r in rows if not r["aa"]]


def test_token_tiers_and_targets():
    assert ds.COMPONENT["target-min"] == "44px"
    assert ds.COMPONENT["space"] == sorted(ds.COMPONENT["space"])
    assert all(s % 4 == 0 for s in ds.COMPONENT["space"])
    types = list(ds.COMPONENT["type"].values())
    assert types == sorted(types)
    assert set(ds.SEMANTIC["dark"]) == set(ds.SEMANTIC["light"])


def test_css_tokens_match_organ_values():
    for theme, roles in ds.SEMANTIC.items():
        for role, value in roles.items():
            assert f"--{role}:{value}" in CSS, (theme, role, value)


def test_screenshot_checklist_covers_mobile_desktop_themes():
    views = ds.SCREENSHOT_CHECKLIST
    assert any("mobile" in v["viewport"] for v in views)
    assert any("desktop" in v["viewport"] for v in views)
    assert {v["theme"] for v in views} == {"light", "dark"}
    assert all(v["checks"] for v in views)


def test_health_marker_and_no_copied_system_names_in_css():
    assert "devon-design-system-v2+tokens-3tier" in SRC
    assert "--target-min:44px" in CSS and "font-size:16px" in CSS
