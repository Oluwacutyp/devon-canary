"""Design-systems mine (jiege2288 post): full token scales + states.

Apple/Material/Fluent/Carbon/Atlassian/Ant distilled into Devon Aurora
values: complete spacing scale, radius, elevation shadows, type ramp with
line-height, state layers, focus ring, selected state, grid/breakpoints.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = (ROOT / "app.py").read_text()
DESIGN = (ROOT / "DESIGN.md").read_text()


def test_full_spacing_scale_defined():
    for tok in ("--space-1:4px", "--space-2:8px", "--space-3:12px",
                "--space-4:16px", "--space-5:24px", "--space-6:32px",
                "--space-7:48px", "--space-8:64px"):
        assert tok in APP, tok


def test_radius_shadow_type_tokens():
    for tok in ("--radius-sm:10px", "--radius-md:14px", "--radius-lg:20px",
                "--radius-pill:999px", "--shadow-1:", "--shadow-2:",
                "--shadow-3:", "--text-xs:12px", "--leading-body:1.5",
                "--measure:760px"):
        assert tok in APP, tok


def test_state_layers_and_focus():
    assert "design-tokens-v3" in APP
    assert ":focus-visible{outline:2pxsolidvar(--focus" in APP.replace(" ", "")
    assert '[aria-selected="true"]' in APP
    assert "color-mix" in APP  # hover/pressed state layers, Material shape


def test_design_md_full_scales():
    for word in ("Spacing", "Grid", "Typography", "Radius", "Shadow",
                 "Breakpoints", "States", "Apple", "Material", "Fluent",
                 "Carbon", "Atlassian", "Ant"):
        assert word in DESIGN, word
    # token front-matter carries the scales, not just prose
    assert re.search(r"spacing:\n(?:.*\n)*?\s+xl: 32px", DESIGN)
