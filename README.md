# Devon — composition with proof, on a Fly Sprite

**Live demo:** https://devon-canary-camdj.sprites.app
**Hack-mas 2026 entry** (Fly.io Sprites + GitHub connector)

Devon doesn't need the tool to exist first — she composes. Give her a messy
request and she builds an ordered plan from her tool registry, executes it
live through the Sprites GitHub connector (the credential never enters the
Sprite), and returns a tamper-evident receipt-hash chain plus a verification
panel. Audience-scoped memory is proven, not claimed: a seeded owner-only
canary appears in owner runs and is verifiably absent in public runs.

## How it works

1. **Compose** — messy natural language → ordered registry plan
   (`github.user → github.repos → github.issues → memory.recall → proof.verify`).
   Sequence, not simultaneity: each step can use the previous step's result
   (issues are fetched for the top repo found in step 2).
2. **Execute via connector** — the app discovers the gateway at runtime with
   `sprite-env connectors find github` and calls GitHub through it. No token
   in code, no credential on the Sprite.
3. **Prove** — every step emits a receipt hash-linked to the previous one;
   `proof.verify` re-walks the chain. Flip any result and verification fails.
4. **Canary** — memory recall is audience-scoped. Run as `public`: canary
   absent. Run as `owner`: canary present. Both verdicts are in the output.

Stdlib only (`app.py`, ~156 lines). Mock mode exists only behind
`DEVON_MOCK=1` and is labelled `mock: true` in every output; the live Sprite
runs `mock: false` against the real connector.

## Try it

- Open the live demo, type a messy request, pick an audience, Run.
- `GET /api/health` → `{"ok": true, "mock": false, "sprite": "devon-canary"}`
- `GET /api/rehearse` → full public-audience run with chain + canary verdict
- `POST /api/run` `{"request": "...", "audience": "owner"|"public"}`

Local: `DEVON_MOCK=1 python3 app.py` then open http://localhost:8080
(mock-labelled). On a Sprite with the GitHub connector attached, just
`python3 app.py`.

## 60-second demo script

1. (0–10s) Open live URL. "Devon doesn't need the tool to exist first — she composes."
2. (10–25s) Messy request, audience=public, Run. Plan appears and executes
   live through the Sprites GitHub connector — no credential in the Sprite.
3. (25–40s) Receipt chain: each step hash-linked, verification panel chain ✓.
4. (40–55s) Switch audience to owner, rerun: canary appears only for owner;
   the public run proved it absent.
5. (55–60s) "Composition with proof, on a Sprite. Devon."
