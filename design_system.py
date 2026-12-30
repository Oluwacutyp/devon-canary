"""Devon design system organ: own tokens, principles, verification loop.

Principles distilled (benchmark credit only, no copied tokens/components):
- Apple HIG: clarity, deference to content, depth; 44pt targets; Dynamic Type.
- Material: three-tier tokens (primitive -> semantic -> component), state
  layers, elevation, accessible color roles.
- Fluent: material/light/motion with purpose, adaptive density.
- Carbon: 2x spacing grid, productive vs expressive type.
- Atlassian: spacing scale, elevation, focus visibility.
- Ant Design: natural, certain, meaningful, growing; seed -> map -> alias.
Devon values/names are Devon's own (Aurora violet field, serif display).
"""
from __future__ import annotations

import re

VERSION = "devon-design-system-v2"

# Tier 1: primitives (raw values, never used directly by components)
PRIMITIVE = {
    "violet-500": "#8b5cf6", "violet-700": "#6d28d9", "violet-300": "#c4b5fd",
    "pink-500": "#ec4899", "cyan-400": "#22d3ee", "lime-400": "#a3e635",
    "amber-400": "#fbbf24", "red-600": "#dc2626", "green-500": "#22c55e",
    "ink-950": "#14101f", "ink-900": "#1d1730", "ink-1000": "#100c1a",
    "paper-50": "#f7f5fc", "paper-0": "#ffffff", "paper-100": "#efebf9",
    "text-dark": "#f4f1ff", "text-dark-mut": "#c9c0e8", "text-dark-faint": "#a99ad6",
    "text-light": "#171321", "text-light-mut": "#4b4365", "text-light-faint": "#5f5482",
}

# Tier 2: semantic roles per theme (components consume these only)
SEMANTIC = {
    "dark": {"bg": "#14101f", "bg-raise": "#1d1730", "bg-sunken": "#100c1a",
             "ink": "#f4f1ff", "mut": "#c9c0e8", "faint": "#a99ad6",
             "accent": "#8b5cf6", "accent-strong": "#6d28d9", "focus": "#c4b5fd",
             "danger": "#f87171", "success": "#4ade80", "warning": "#fbbf24",
             "info": "#38bdf8"},
    "light": {"bg": "#f7f5fc", "bg-raise": "#ffffff", "bg-sunken": "#efebf9",
              "ink": "#171321", "mut": "#4b4365", "faint": "#5f5482",
              "accent": "#8b5cf6", "accent-strong": "#6d28d9", "focus": "#6d28d9",
              "danger": "#b91c1c", "success": "#15803d", "warning": "#b45309",
              "info": "#0369a1"},
}

# Tier 3: component/state/motion/layout tokens
COMPONENT = {
    "target-min": "44px",          # Apple 44pt / Material 48dp floor, Devon 44
    "target-compact": "40px",      # dense desktop rows only, never primary
    "state-hover-opacity": ".08", "state-pressed-opacity": ".12",
    "state-disabled-opacity": ".38",
    "space": [0, 4, 8, 12, 16, 24, 32, 48, 64],   # 4pt base, 8pt rhythm
    "radius": {"sm": 10, "md": 14, "lg": 20, "pill": 999},
    "type": {"xs": 12, "sm": 13.5, "base": 15.5, "lg": 17, "xl": 20, "2xl": 26},
    "z": {"base": 0, "sticky": 10, "nav": 45, "modal": 60,
          "call": 70, "toast": 80, "skip": 99},
    "breakpoints": {"mobile": 760, "tablet": 900, "desktop": 901},
    "motion": {"dur": "180ms", "dur-slow": "320ms",
               "ease": "cubic-bezier(.22,.9,.28,1)"},
    "grid": {"gap": 16, "gap-mobile": 8, "doors-mobile-cols": 2,
             "composer-cols-mobile": 4, "minmax-guard": "min(100%,Npx)"},
    "form": {"font-size": "16px", "field-min-height": "48px",
             "label": "visible-or-aria", "invalid": "user-invalid+aria-invalid"},
    "gradient": {"primary": ["#6d28d9", "#be185d"],
                 "primary-white-contrast-min": 6.04,
                 "forced-colors": "CanvasText solid",
                 "prefers-contrast": "solid ink"},
}

PRINCIPLES = [
    "Content first: chrome defers, one primary action per view.",
    "Tokens only: components consume semantic roles, never raw hex.",
    "44px minimum touch target; compact 40px only for dense desktop rows.",
    "State is visible: hover/pressed/focus/disabled/selected all distinct.",
    "Contrast AA minimum (4.5:1 body, 3:1 large/UI) in both themes.",
    "4pt spacing base, 8pt rhythm; type scale monotonic, 16px mobile input.",
    "Motion explains change, <=320ms, reduced-motion honored.",
    "Safe areas + no horizontal scroll at 360px; screenshot-verify both themes.",
]

SCREENSHOT_CHECKLIST = [
    {"viewport": "mobile 390x844", "theme": t, "route": r,
     "checks": ["no h-scroll", "tabbar+safe-area", "composer above keyboard zone",
                "44px targets", "toast not covering send", "text not clipped"]}
    for t in ("light", "dark")
    for r in ("landing", "chat empty", "chat thinking+queue", "doors",
              "browser card", "activity", "settings")]
SCREENSHOT_CHECKLIST += [
    {"viewport": "desktop 1440x900", "theme": t, "route": r,
     "checks": ["sidebar active state", "focus ring visible tabbing",
                "hover states", "max line-length ~760px chat", "no orphan doors"]}
    for t in ("light", "dark")
    for r in ("landing", "chat", "browser panel", "doors")]


def _lum(hexcolor):
    c = [int(hexcolor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


def token_contrast_report():
    rows = []
    for theme, roles in SEMANTIC.items():
        for fg in ("ink", "mut", "faint", "danger", "success", "warning", "info"):
            for bg in ("bg", "bg-raise"):
                rows.append({"theme": theme, "fg": fg, "bg": bg,
                             "ratio": contrast(roles[fg], roles[bg]),
                             "aa": contrast(roles[fg], roles[bg]) >= 4.5})
    return rows


def audit_css(css):
    """Verification loop: static checks over the served stylesheet."""
    checks = []

    def add(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    add("marker-v2", VERSION in css)
    for tok in ("--target-min:44px", "--danger", "--success", "--warning",
                "--info", "--state-disabled-opacity", "--z-toast",
                "--space-7", "--space-8"):
        add(f"token {tok}", tok in css)
    add("focus-visible", ":focus-visible" in css)
    add("reduced-motion", "prefers-reduced-motion" in css)
    add("forced-colors", "forced-colors" in css)
    add("prefers-contrast", "prefers-contrast" in css)
    add("safe-area", "env(safe-area-inset-bottom)" in css)
    add("mobile-input-16px", bool(re.search(
        r"@media\(max-width:760px\)[^}]*#q[^{]*\{[^}]*font-size:16px", css, re.S))
        or "input-no-zoom" in css)
    add("disabled-state", ":disabled" in css and "state-disabled" in css)
    # grids/forms/gradients v2 closure (fix37): final-cascade law,
    # not first-block intent — later blocks had undone all of these
    v2 = css[css.find("grids-forms-gradients-v2"):]
    add("tap-targets-44-final",
        ".msgactions .mini{min-height:44px}" in v2
        and ".suggest{min-height:44px!important}" in v2
        and ".thread .iconbtn{flex:0 0 44px" in v2)
    add("composer-grid-phone",
        '"stop stop send send"' in v2
        and "repeat(4,minmax(44px,1fr))" in v2)
    add("doors-grid-phone",
        "@media(max-width:760px){.doors{grid-template-columns:"
        "repeat(2,minmax(0,1fr))}}" in v2)
    add("form-font-16-all", "input,select,textarea{font-size:16px}" in v2)
    add("validation-state",
        ":user-invalid" in v2 and '[aria-invalid="true"]' in v2)
    add("gradient-forced-colors",
        "@media(forced-colors:active){.grad{background:none;"
        "color:CanvasText" in v2
        and "button:hover{background-image:linear-gradient("
            "135deg,#6d28d9,#be185d)" in v2)
    # theme parity: every semantic role present in a body.light block
    # (fix34: counting occurrences anywhere passed with light --ink
    # deleted, aurora/midnight blocks masked the hole)
    light = "".join(re.findall(r"body\.light\{[^}]*\}", css))
    for role in SEMANTIC["dark"]:
        add(f"parity --{role}", f"--{role}:" in light)
    # z-stack order: toast above modal above nav/tabbar (fix34 render:
    # token --z-toast:40 sat under modal 60 and tabbar 45)
    def _z(name):
        m = re.search(rf"--z-{name}:(\d+)", css)
        return int(m.group(1)) if m else -1
    add("z-stack toast>modal>nav", _z("toast") > _z("modal") > _z("nav"),
        f"toast={_z('toast')} modal={_z('modal')} nav={_z('nav')}")
    # hardcoded hex outside token definitions = drift (report, soft cap)
    body = re.sub(r"(?::root|body\.light(?:\.aurora-theme)?|"
                  r"body\.midnight)\{[^}]*\}", "", css)
    hexes = re.findall(r"#[0-9a-fA-F]{6}\b", body)
    add("hardcoded-hex-budget", len(hexes) <= 260, f"{len(hexes)} raw hex in components")
    fails = [c for c in checks if not c["ok"]]
    contrast_fails = [r for r in token_contrast_report()
                      if r["fg"] in ("ink", "mut") and not r["aa"]]
    return {"version": VERSION, "checks": checks, "passed": len(checks) - len(fails),
            "failed": fails, "contrast_body_fails": contrast_fails,
            "ok": not fails and not contrast_fails}


def design_status():
    rep = token_contrast_report()
    return {"version": VERSION, "principles": len(PRINCIPLES),
            "tokens": {"primitive": len(PRIMITIVE),
                       "semantic_per_theme": len(SEMANTIC["dark"]),
                       "component_groups": len(COMPONENT)},
            "contrast_aa_pairs": f"{sum(r['aa'] for r in rep)}/{len(rep)}",
            "screenshot_views": len(SCREENSHOT_CHECKLIST)}
