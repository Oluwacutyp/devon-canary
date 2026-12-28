# Brain fallback — Gemini primary, Groq fallback

Death order: both providers, Gemini primary, Groq fallback, secure
grants, wire live. Merlin owns the brain build (chat insertion,
two-phase lock-safe call, write-confirm/rule guard); this lane owns
measurement/redaction/contract. No keys in this repo, chat, env
values in receipts, or on the Sprite.

## Chain (health `brain_chain: ["gemini", "groq"]`, day
`today-board-v13-brain-operator-entry`)

1. Gemini (primary) — Custom API connector `gemini`, base
   `https://generativelanguage.googleapis.com/v1beta/openai/`,
   model env `GEMINI_MODEL`, default `gemini-2.5-flash`.
2. Groq (fallback, only after Gemini attempted) — Custom API
   connector `groq`, base `https://api.groq.com/openai/v1`,
   model env `GROQ_MODEL`, default `openai/gpt-oss-120b`.
3. Deterministic routing — named fallback, never dressed as model.

Model ids must be pinned from the live `GET models` list once
grants exist; do not guess ids from guides.

## Secure grants (death hand)

- Create Groq + Gemini keys; paste only into the Sprites dashboard
  as two Custom API connectors (Bearer attached by the gateway,
  keys never on the Sprite).
- Grant both connectors only to the devon-canary Sprite; path
  policy `POST chat/completions` (+ `GET models` for probing).
- Provider spend/rate caps through Jan 7; daily budget + guest
  allowance decided by death. Env keys on the Sprite are the
  not-recommended fallback (proof drawer names env-held honestly;
  `GROQ_API_KEY`/`gsk_`/`AIza` shapes are redacted everywhere).

## Earning `brain.live`

Only a fresh signed provider receipt earns it, per scope:
`record_brain_provider_receipt(...)` validates then signs a
`brain.provider` receipt (provider, model, chain_attempted —
`["gemini"]` or `["gemini", "groq"]` — latency_ms, usage,
request_id_hash, fresh_at, cap_enforced, timeout_ms). Forged,
stale (>3600s), future, cross-scope, legacy, or mock receipts earn
nothing; a key/contract/fallback reply earns nothing.
`brain_not_live` clears only in a scope with a fresh valid leg.

## Measurement

```
python3 tools/brain_measure.py --expected-build <full-40 main head> \
  --receipt brain.json [--owner-key-env DEVON_OWNER_KEY]
```

Gate-first (stamp exact full-40 + v12 union fields; blocked =
exit 3, zero checks; unreachable = exit 1). Pass needs both legs
(Gemini primary + Groq fallback-after-Gemini) fresh in the measured
scope; no legs = `blocked_brain_not_live`, one leg =
`blocked_fallback_not_proven`. Receipt is a self-reported log;
`live_proven` only on the pinned Sprite host. Chat: `brain status`.
State: `state.brain` (chain + measurement legs + contract).

Operator stage: `brain_measure` is stage 4 of
`tools/operator.py` (health `brain_operator:
brain-operator-stage-v1`); aggregate verdict propagates
`blocked_brain_not_live` / `blocked_fallback_not_proven`
(exit 3), and submission rehearsal requires the brain stage
pass with both legs — env `model_key` earns nothing either
way. Proof drawer: one leg clears `brain_not_live` but adds
`brain_fallback_not_proven` until Groq leg is fresh.

Residuals: HMAC verified server-side (external tool rechecks
structure/freshness/consistency only); guest-scope pass needs
a guest provider call (owner scope via `--owner-key-env`);
cap_enforced/fresh_at caller-asserted in the signed receipt.
