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
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  xl: 32px
  xxl: 48px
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

## Token scales (design-tokens-v3, mined 2026-12-29)

Source post: x.com/jiege2288/status/2137735354224418903 — six big-tech
design systems as an AI skill. Values below are Devon Aurora's own,
shapes distilled with credit; nothing copied component-for-component.

| System | What Devon took |
|---|---|
| Apple HIG | clarity/deference/depth, 44pt targets, Dynamic Type respect |
| Material 3 | 3-tier tokens, state layers (.08/.12), elevation steps, color roles |
| Fluent 2 | 4px base grid, layered shadows, sentence case, purposeful motion |
| Carbon | 2x spacing rhythm, productive type, breakpoint discipline |
| Atlassian | spacing scale, visible focus, elevation for overlays only |
| Ant | seed -> map -> alias certainty, one primary action |

### Spacing
4pt base, 8pt rhythm: 0 / 4 / 8 / 12 / 16 / 24 / 32 / 48 / 64
(`--space-0..8`). Component padding from the small end, layout gaps
16 mobile / 24 desktop (`--page-pad`, `--grid-gap`). Off-scale values
(10/14/18px) are drift — audit 2026-12-29: 221/570 spacing values
off-scale, mostly 10px (82) and 14px (47); new code uses tokens only.

### Grid
Single column phone, sidebar + measure column desktop. Content measure
760px (`--measure`) for chat/prose. Breakpoints: 520 / 600 / 760 /
900 / 980 — consolidate new work to 600 (phone), 760 (tablet),
901 (desktop sidebar).

### Typography
Inter; scale 12 / 13.5 / 15.5 / 17 / 20 / 26 (`--text-xs..2xl`),
leading 1.25 headings / 1.5 body, sentence case, 16px mobile inputs
(no iOS zoom), labels 12px caps only for eyebrows.

### Color
Semantic roles only in components (bg, bg-raise, ink, mut, faint,
accent, accent-strong, focus, danger, success, warning, info), both
themes AA 4.5:1 body. Purple aurora, light field default, never black
background. Raw hex in components is drift (budget in audit_css).

### Radius
10 / 14 / 20 / 999 (`--radius-sm/md/lg/pill`): controls md, cards lg,
chips pill. 99px/18px/22px one-offs are drift.

### Shadow
Three elevation steps (`--shadow-1/2/3`): card rest, hover/raised,
overlay/dialog. Violet-tinted, never pure black; elevation = importance,
not decoration.

### States
Hover .08 accent layer, pressed .12, selected .16 + ink, disabled .38
opacity + not-allowed, focus-visible 2px `--focus` ring offset 2px.
Every interactive element shows all applicable states; 44px min target.

### Motion
180ms standard / 320ms slow, ease cubic-bezier(.22,.9,.28,1),
prefers-reduced-motion honored, motion explains change only.
