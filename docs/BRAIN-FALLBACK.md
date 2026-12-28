# Brain fallback — Gemini primary, Groq fallback

Death order: both providers, Gemini primary, Groq fallback, secure
grants, wire live. Brain build landed (chat insertion, two-phase
lock-safe call, write-confirm/rule guard, spend cap, redaction,
fake-transport tests); grants/caps/deploy/live proof remain
operator steps — landed is not live. No keys in this repo, chat,
env values in receipts, or on the Sprite.

## Runtime (health `brain_runtime: brain-runtime-v1`)

- Doors: `brain probe` (Gemini leg), `brain probe fallback`
  (forced Groq leg: Gemini really attempted with an invalid probe
  model, provider rejects, then Groq — `chain_attempted` honest),
  `ask brain <text>`, plus unscripted chat fallback when enabled.
  Deterministic doors always win first; brain is reply-only and
  executes no writes.
- Two-phase lock-safe: reserve per-scope daily spend + build
  redacted own-scope context under the home lock → provider call
  with no lock held → settle spend + record receipt under lock.
  A slow provider never blocks other scopes.
- Caps: default 50 calls / 200k tokens per scope per day
  (`DEVON_BRAIN_DAILY_CALL_CAP` / `DEVON_BRAIN_DAILY_TOKEN_CAP`),
  `DEVON_BRAIN_TIMEOUT_MS` (default 15000), `DEVON_BRAIN_MAX_TOKENS`
  (default 512). Cap check is before any call; failed legs keep
  the reservation spent (provider may bill); usage-missing fails
  the leg — usage is never estimated into a receipt.
- Transport: OpenAI-compatible `POST chat/completions` via the
  Sprites Custom API connector gateway (`sprite-env connectors
  find gemini|groq`, credential attached by gateway), or
  `GEMINI_GATEWAY`/`GROQ_GATEWAY` env, or env key direct to the
  provider base (named fallback). No redirects; provider error
  bodies discarded, named status only (`gemini_http_503` etc.).
- Enable: `DEVON_BRAIN=1` only after grants + caps land. Env keys
  alone never enable spend. Mock mode never calls or receipts;
  fake transport is refused unless `DEVON_BRAIN_FAKE=1`
  (test-only). Secret-shaped input is refused before any call;
  secret-shaped model output is redacted whole.

## Chain (health `brain_chain: ["gemini", "groq"]`, day
`today-board-v40-doors25`)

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
  allowance decided by death, then set `DEVON_BRAIN=1` (+ cap env
  if defaults differ) and redeploy the exact head. Env keys on
  the Sprite are the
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
cap_enforced is now runtime-enforced (reservation gate) but the
signed field itself remains caller-asserted to external tools;
connector gateway path shape (`<gateway>/chat/completions`) is
unproven until grants land and a live probe succeeds.
