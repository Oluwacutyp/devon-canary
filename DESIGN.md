---
name: Devon Aurora
colors:
  primary: "#7c3aed"
  secondary: "#ec4899"
  tertiary: "#06b6d4"
  neutral: "#f5f3ff"
  surface: "#ffffff"
  ink: "#1e1b4b"
  muted: "#5b21b6"
typography:
  h1:
    fontFamily: Inter
    fontSize: 2rem
  body-md:
    fontFamily: Inter
    fontSize: 1rem
  label-caps:
    fontFamily: Inter
    fontSize: 0.75rem
rounded:
  sm: 8px
  md: 14px
  lg: 20px
spacing:
  sm: 8px
  md: 16px
  lg: 24px
components:
  button-primary:
    backgroundColor: {colors.primary}
    textColor: "#ffffff"
    rounded: {rounded.md}
  card:
    backgroundColor: {colors.surface}
    textColor: {colors.ink}
    rounded: {rounded.lg}
---

## Overview
Purple aurora on a light field — never a black background. Tokens give exact values; this prose says why: warmth and proof, readable on a phone in daylight.

## Colors
Primary violet carries action, pink is the spark, cyan is focus. Ink on neutral passes WCAG AA.

## Design system v2 (devon-design-system-v2)
Own three-tier tokens in `design_system.py` (primitive -> semantic -> component),
values are Devon's Aurora field, not copied from any benchmark. Principles
distilled with credit: Apple clarity/deference/44pt targets, Material state
layers + token tiers, Fluent purposeful motion, Carbon 2x grid, Atlassian
spacing/focus, Ant seed->map->alias certainty.
Semantic roles (both themes, AA contrast verified): bg, bg-raise, bg-sunken,
ink, mut, faint, accent, accent-strong, focus, danger, success, warning, info.
Component: 44px min target (40px dense desktop only), 4pt spacing base,
state opacities hover .08 / pressed .12 / disabled .38, z scale, 180/320ms motion.
Verification loop: `python3 tools/design_check.py` (audit + contrast, exit 1 on
fail) and `--checklist` for the 22-view screenshot matrix (mobile 390x844 +
desktop 1440x900, light+dark, landing/chat/doors/browser/activity/settings:
no h-scroll, safe-area, targets, toast/send, focus ring, clipped text).
