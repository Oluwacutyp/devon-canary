# Brain — Groq primary, never fallback

Groq is the primary (and only live-earning) brain provider:
live only on a validated Groq receipt, never fallback.
Deterministic routing is the named fallback when no validated
receipt exists, and is never dressed as a model reply.
Brain build landed (chat insertion, two-phase lock-safe call,
write-confirm/rule guard, spend cap, redaction, fake-transport
tests); grants/caps/deploy/live proof remain operator steps —
landed is not live. No keys in this repo, chat, env values in
receipts, or on the Sprite.

## Runtime (health `brain_runtime: brain-runtime-v1`)

- Doors: `brain status`, `brain probe`, `ask brain <text>`,
  plus unscripted chat when enabled. Deterministic doors always
  win first; brain is reply-only and executes no writes.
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
  Sprites Custom API connector gateway for Groq (credential
  attached by gateway), or `GROQ_GATEWAY` env, or env key direct
  to the provider base (named fallback). No redirects; provider
  error bodies discarded, named status only.
- Enable: `DEVON_BRAIN=1` only after grants + caps land. Env keys
  alone never enable spend. Mock mode never calls or receipts;
  fake transport is refused unless `DEVON_BRAIN_FAKE=1`
  (test-only). Secret-shaped input is refused before any call;
  secret-shaped model output is redacted whole.

## Chain (day `today-board-v47-doors32`)

1. Groq (primary) — Custom API connector `groq`, base
   `https://api.groq.com/openai/v1`, model env `GROQ_MODEL`,
   default `openai/gpt-oss-120b`. Live only on a validated
   Groq receipt; never fallback.
2. Deterministic routing — named fallback, never dressed as model.

Model ids must be pinned from the live `GET models` list once
grants exist; do not guess ids from guides.

## Secure grants (operator hand)

- Create a Groq key; paste only into the Sprites dashboard as a
  Custom API connector (keys never on the Sprite).
- Grant the connector only to the devon-canary Sprite; path
  policy `POST chat/completions` (+ `GET models` for probing).
- Provider spend/rate caps through Jan 7; daily budget + guest
  allowance decided by the operator, then set `DEVON_BRAIN=1`
  (+ cap env if defaults differ) and redeploy the exact head.

## Earning `brain.live`

Only a fresh validated Groq receipt earns it, per scope:
`record_brain_provider_receipt(...)` validates then signs a
`brain.provider` receipt (provider, model, latency_ms, usage,
request_id_hash, fresh_at, cap_enforced, timeout_ms). Forged,
stale (>3600s), future, cross-scope, legacy, mock, fallback, or
swapped-provider receipts earn nothing. `brain_not_live` clears
only in a scope with a fresh validated Groq receipt.

## Measurement

```
python3 tools/brain_measure.py --expected-build <full-40 main head> \
  --receipt brain.json [--owner-key-env DEVON_OWNER_KEY]
```

Gate-first (stamp exact full-40; blocked = exit 3, zero checks;
unreachable = exit 1). Pass needs a validated Groq receipt fresh
in the measured scope, never fallback; no validated receipt =
`blocked_brain_not_live`. Receipt is a self-reported log;
`live_proven` only on the pinned Sprite host. Chat:
`brain status`. State: `state.brain`.

Operator stage: `brain_measure` is stage 4 of
`tools/operator.py`; aggregate verdict propagates
`blocked_brain_not_live` (exit 3), and submission rehearsal
requires the brain stage pass on a validated Groq receipt —
env `model_key` earns nothing either way.

Residuals: HMAC verified server-side (external tool rechecks
structure/freshness/consistency only); guest-scope pass needs
a guest provider call (owner scope via `--owner-key-env`);
connector gateway path shape is unproven until grants land and
a live probe succeeds.
