# Gemini toolkit lane — mined, adapted, verdicts

Lane `lane-gemini-toolkit` off main `5074e44`. Nineteen named repos/topics
were inspected shallow (depth-1, blob-filtered, `/tmp`); patterns that
earned their place were re-implemented originally in Devon's stdlib
monolith (`app.py`, toolkit section + browser tool shapes), wired into
chat, `POST /api/toolkit`, state, health, and the `#/toolkit` page.
License was never a blocker; fit was. Nothing here is vendored code.

## What a user can do now

- Chat: `design system` · `extract: <text>` · `plan check: <plan>` ·
  `build ui: tasks|memory|identity|day` · `skills` · `agent card` ·
  `modern scan: <html>`
- Toolkit page: design tokens + skills + offline tiers, agent-UI
  builder (rendered, buttons work), grounded extraction with
  highlighted spans, goldfish plan review, on-device vision detectors.
- Browser page/API: DevTools-style `snapshot` (stable uids, token-
  optimized text), `wait_for`, `fill_form` by uid, `network`,
  `performance`, `console` (honest: fetch engine has no JS runtime;
  real console capture rides the CDP lane `lane-real-browser`
  `8f90e52`, same tool names/shapes so the engine swaps underneath),
  `audit` (lighthouse-lite structure/a11y), `list_pages`. Errors are
  self-healing: every refusal names the fix.
- API (`POST /api/toolkit`): `overview, design, design_lint,
  design_set, build_ui, a2ui_validate, a2ui_render, extract,
  plan_review, plan_approve, skills, skill_add, skill_match,
  modern_scan, a2a, workflow_run, discovery_parse, device_plan,
  context, context_set, confirm_policy, checkpoint,
  checkpoint_restore, harness_eval, agent_card`.
- `GET /.well-known/agent-card.json` — A2A discovery.

## Per-repo verdicts (inspected HEAD)

| Repo | HEAD | Verdict |
|---|---|---|
| google-gemini/gemini-cli | `6506765` | **Used (patterns):** per-user context file (DEVON.md shape), confirmation-policy modes (`careful`/`confirm-all`/`auto`), checkpoints with restore. Rejected: the CLI itself — Devon is the surface, and free-tier Gemini CLI is superseded upstream. |
| addyosmani/agent-skills | `702dac3` | **Used:** define→plan→build→verify→review→ship lifecycle coverage in the plan gate; skill format + progressive disclosure. |
| google/skills | `ecdd166` | **Used (pattern):** installable Agent Skills index; user skills install per-home, body loads only on trigger match (also injected into the brain prompt). Rejected: Google Cloud skills content — wrong domain for a personal agent. |
| ChromeDevTools/chrome-devtools-mcp | `82a3d7e` | **Used heavily:** tool taxonomy + design principles (token-optimized summaries, small deterministic blocks, self-healing errors, reference-over-value) → snapshot uids, wait_for, fill_form, network/performance receipts, audit. Rejected: Puppeteer/Node runtime — CDP lane owns the real engine; these shapes compose with it. |
| GoogleChrome/modern-web-guidance | `f86bda7` | **Used:** legacy-pattern scanner with modern replacements + score; `modern-web` builtin skill. |
| Harness2 | — | **Not inspected:** the search result naming it failed a safety check, so it was not fetched. The harness shape (components inventory + eval gate) was implemented from the task brief only: `harness_components` + `harness_eval` (deterministic cases, scored). Re-mine from a clean source before claiming more. |
| google/adk-python | `ff720bd` | **Used (pattern):** workflow graph — sequential/parallel/loop (capped) nodes over Devon tools, `output_key` state chaining, event log. Rejected: ADK runtime dependency (stdlib monolith, Sprite). |
| a2aproject/A2A | `bdd9c9e` | **Used:** agent card at `/.well-known/agent-card.json`, JSON-RPC `message/send` (real chat path), `tasks/get`, `tasks/cancel`, task lifecycle persisted per scope. |
| google/artemis | `351ca84` | **Used (pattern only):** observe→act→verify device plan with element-index/coordinate/visual targeting ladder. **Rejected execution:** no Android device paired to the Sprite — plans queue honestly as `queued-no-device`, never faked. |
| google-gemini/demolab | `19edd06` | **Used:** deep-research + frontend-design as builtin skills (original wording, Devon-tuned). Rejected: nano-banana parallax pipeline (Node/sharp, wrong surface). |
| google/elephant-goldfish-model | `b3f67f` | **Used:** elephant drafts with context, goldfish reviews the plan text fresh; findings block approval (`plan_approve` gate), destructive-without-rollback and ship-before-verify are errors. |
| google-labs-code/design.md | `326ec86` | **Used heavily:** DESIGN.md format — YAML tokens + rationale prose, `{token}` references, lint (broken refs, WCAG contrast, near-black background refused), token diff, CSS variable export. Repo root `DESIGN.md` is Devon's own, lint-clean. Per-user design persists and saves as an artifact. |
| google-labs-code/stitch-skills | `5f0a59a` | **Used (pattern):** design-to-components — tokens drive A2UI component rendering (card/button/chip styles from the user's design). Rejected: Stitch MCP/API-key dependency. |
| google/A2UI | `e74d67e` | **Used heavily:** agent UI as validated data, never code — catalog components, `createSurface`/`updateComponents`/`updateDataModel` messages, data-path binding, event allowlist, executable props/unsafe URLs refused, safe escaped HTML rendering. Builders use real home data (tasks/memory/identity/day). |
| google/langextract | `2f0cef6` | **Used:** span-grounded extraction — every value maps to exact start/end offsets, chunking with overlap + dedupe for long text, custom schema classes (regex, validated), highlighted visual HTML, artifact saved. Deterministic offline rung; no ungrounded values. |
| google-research/timesfm | `ea457bd` | **Note only (per brief):** zero-shot time-series foundation model. GoldenSwing note: candidate *evidence input* for forecast horizons (point + interval), to be measured walk-forward inside the composed judgment system before any vote — never a signal by itself, never in Canary. No Canary code. |
| google-ai-edge/mediapipe | `e41c6b6` | **Used (pattern):** on-device vision tasks via the phone's built-in ShapeDetectors (barcode/text/face) in the Toolkit page — frames never leave the device, unsupported browsers say so. Rejected: bundling MediaPipe models/wasm into the Sprite PWA now; it is the named upgrade rung. |
| googleworkspace/cli | `a03c82b` | **Used (pattern):** discovery-driven command surface — parse OpenAPI 3 or Google Discovery documents into an operation catalog at runtime instead of hardcoding endpoints. Rejected: Workspace OAuth execution here (connectors own credentials; catalog is the earning part). |
| google-ai-edge/gallery | `8f9a716` | **Used (pattern):** offline capability tiers — deterministic local tasks named, queued-when-offline named, small-model allowlist pattern (size + task before download) adopted as catalog shape, no model bundled or faked. |

## Composition notes

- Browser tool shapes (`snapshot/wait_for/fill_form/network/console/
  performance/audit`) match the CDP lane's vocabulary so merging
  `lane-real-browser` swaps the engine, not the interface. The fetch
  engine's console is labelled empty-with-reason, never invented.
- Skills + context file feed the brain prompt (matched skill only,
  capped) — progressive disclosure end to end.
- Plan gate respects the confirm policy; workflow loop is capped;
  A2UI events are allowlisted; extraction regexes are validated and
  length-capped; skills/context refuse secret-shaped text.
- State: `state.toolkit` (design, skill index, surfaces, reviews,
  confirm mode, offline tiers), health `gemini_toolkit` marker.
  Service-worker version deliberately untouched (neighbour suites pin
  `devon-v45`; the shell is no-cache).

## Tests

`tests/test_gemini_toolkit.py` — 24 tests, failing-first (missing
`toolkit_action`), now green: design lint/diff/persistence/isolation,
A2UI validation/binding/rendering, browser snapshot/fill_form/wait_for/
audit, extraction spans/chunking/schema, plan gate block/approve,
skills disclosure/match/refusals, modern scan, A2A lifecycle, ADK
workflow + caps, discovery parsing (OpenAPI + Google), offline/device
honesty, context/checkpoint/policy, harness eval, chat + surface.
