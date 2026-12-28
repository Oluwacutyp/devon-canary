# Automation readiness (cron wake)

Deterministic prep converging the existing automation endpoint,
operator runbook, and evidence bundle. Nothing here installs cron,
redeploys, grants connectors, or claims live: grants/redeploy/cron
installation are operator hand steps, named, never claimed done.

## Door

- Chat: `automation status` / `cron checklist` — configured,
  recorded signed receipt, freshness, checklist, next hand step.
  Key values never appear.
- Endpoint: `POST /api/automation/wake`, header
  `X-Devon-Automation-Key` (Sprite env `DEVON_AUTOMATION_KEY`,
  >=32 mixed) + `DEVON_AUTOMATION=1`, JSON `{"nonce": "<unique
  per run, 8-128 safe chars>"}`. Owner home only, replayed nonce
  returns the same receipt, at most 1 wake/minute.
- `state.proof.automation.readiness`
  (`automation-readiness-v1`): checklist (flag/key/cron/fresh),
  cron-spec template, next hand step. Env configured is **not**
  cron recorded — only a fresh (<=36h) signed automation wake
  receipt clears the `proactive_automation_*` blocker.

## Tool

```text
python3 tools/automation_readiness.py spec \
  --base https://<sprite-host> --daily 07:00
python3 tools/automation_readiness.py check-env   # names only
python3 tools/automation_readiness.py checklist
python3 tools/automation_readiness.py verify-wake \
  --receipt wake.json [--previous-seq N]
```

- `spec`: deterministic cron expression + request (key as
  `${DEVON_AUTOMATION_KEY}` placeholder, never a value), expected
  response fields, checklist. Plain https origin only (http only
  localhost), no credentials/query in base.
- `check-env`: names-only env checklist (mock unset, full-40
  build SHA shape, automation flag/key strength, owner/receipt/
  canary presence). Exit 3 when blocked. Presence earns no cron
  or live claim.
- `verify-wake`: fake-leg shape/freshness verification of a saved
  wake response (action/source/wake_at within 36h, signed-receipt
  recorded + fresh flags, seq order, no automation blocker;
  replayed nonce is idempotent, not a new wake). HMAC is verified
  server-side in `app.py`; a self-reported payload is not live
  proof. Exit 3 when not verified.

## Operator order

Redeploy exact main + env (names only) → generate spec → install
in Sprites cron (hand) → first wake → `verify-wake` → proof drawer
shows recorded + fresh, no `proactive_automation_*` blocker.
Brain grants/legs and connector freshness are separate blockers
and stay named until earned.
