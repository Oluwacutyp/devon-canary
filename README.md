# Devon — composition with proof, on a Fly Sprite

**Live demo:** https://devon-canary-camdj.sprites.app
**Hack-mas 2026 entry** (Fly.io Sprites + GitHub connector)

Devon doesn't need the tool to exist first — she composes. Give her a messy
request and she builds an ordered plan from her tool registry, executes it
live through the Sprites GitHub connector (the credential never enters the
Sprite), and returns a tamper-evident, HMAC-signed receipt-hash chain plus a
verification panel. Audience-scoped memory is proven, not claimed: a seeded
owner-only canary appears only in key-authorized owner runs and is verifiably
absent in public runs.

## How it works

1. **Compose** — messy natural language → ordered registry plan
   (`github.user → github.repos → github.issues → memory.recall → proof.verify`).
   Sequence, not simultaneity: each step can use the previous step's result
   (issues are fetched for the top repo found in step 2).
2. **Execute via connector** — the app discovers the gateway at runtime with
   `sprite-env connectors find github` and calls GitHub through it. No token
   in code, no credential on the Sprite.
3. **Prove** — every step emits a receipt hash-linked to the previous one and
   binding the actual result; the bundle is HMAC-signed. `POST /api/verify`
   re-walks it: flip any result or receipt (the UI's Tamper test does this)
   and verification fails. Unkeyed hashes alone would be reforgeable, so
   authenticity rests on the signature, not the chain alone.
4. **Canary** — memory recall is audience-scoped and the owner audience is
   **not client-asserted**: it requires the `DEVON_OWNER_KEY` secret
   (`X-Devon-Owner-Key` header / UI password field). Picking "owner" without
   the key runs as public (`owner_locked: true`), canary absent, private
   repos filtered out. The canary value comes from `DEVON_CANARY` or is
   generated per boot — never in source or client code.

Stdlib only (`app.py`). Mock mode exists only behind `DEVON_MOCK=1` and is
labelled `mock: true` in every output; the live Sprite runs `mock: false`
against the real connector. All output is UTF-8 (`charset=utf-8`); raw JSON
lives behind a collapsed "Raw JSON receipt" details element, the designed
cards are the demo surface.

## Try it

- Open the live demo, type a messy request, pick an audience, Run.
  Owner demo: also enter the owner key.
- `GET /api/health` → `{"ok": true, "mock": false, "sprite": "devon-canary", ...}`
- `GET /api/rehearse` → full public-audience run with chain + canary verdict
- `POST /api/run` `{"request": "...", "audience": "owner"|"public"}`
  (+ `X-Devon-Owner-Key` header for owner)
- `POST /api/verify` with a run bundle → `{"valid": bool, "reason": "..."}`

Local: `DEVON_MOCK=1 DEVON_OWNER_KEY=demo python3 app.py` then open
http://localhost:8080 (mock-labelled). Tests:
`python3 -m unittest discover -s tests -v` (9 tests: canary leak, owner lock,
private-repo filtering, tamper/reforge, encoding/input validation).
On a Sprite with the GitHub connector attached, set `DEVON_OWNER_KEY`
(and optionally `DEVON_CANARY`, `DEVON_RECEIPT_KEY` so signatures survive
restarts) in the Sprite env, then just `python3 app.py`.

## 60-second demo script

1. (0–10s) Open live URL. "Devon doesn't need the tool to exist first — she composes."
2. (10–25s) Messy request, audience=public, Run. Plan appears and executes
   live through the Sprites GitHub connector — no credential in the Sprite.
3. (25–40s) Receipt chain: each step hash-linked, verification panel chain ✓.
   Hit **Tamper test**: forged copy → INVALID; **Re-verify** → VALID.
4. (40–55s) Switch audience to owner *without* the key, rerun: owner locked,
   canary absent. Enter the owner key, rerun: canary appears only now.
5. (55–60s) "Composition with proof, on a Sprite. Devon."

## Births-and-ships + sabotage-repair

Ask for a tool that doesn't exist ("birth a tool that scores my repos
health and flags stale ones after 30 days, ship a PR"): Devon generates
the organ code + its own test, runs the test on the Sprite, registers it
in the live catalog (`/api/catalog`), executes it on real connector data,
and ships a real branch + PR in this repo through the Sprites GitHub
connector (deterministic branch, rate-limited, PR never auto-merged).
First born organ: `repo_health_30d` — PR #1, created by Devon herself.

Sabotage it: the **Sabotage it** button forges a result and mutates a
receipt in-frame. Devon catches the mismatch (`POST /api/repair`), names
the mismatched tool, re-executes the original request live, and chains a
repair receipt to the tamper event hash — tamper latency and repair
success measured on screen.
