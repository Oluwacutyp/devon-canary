# Evidence bundle — final compiler + grants hand-step verifier

Prep only. This tool never deploys, posts, submits, or handles
keys. Health: `day: today-board-v47-doors32`,
`evidence_bundle: evidence-bundle-v1`. In-app: `evidence bundle`
chat / `state.evidence` (plan only, `bundle_ready: false`,
`ran_in_app: false`).

## One command (after redeploy + grants)

```text
python3 tools/evidence_bundle.py --expected-build <full-40 main head> \
  --operator-receipt operator.json \
  --submission-receipt submission-rehearsal.json \
  --entry-receipt entry-readiness.json \
  --brain-guest-receipt brain-guest.json \
  --brain-owner-receipt brain-owner.json \
  --grants-caps-confirmed --automation-cron-confirmed \
  --entrant-confirmed --billing-confirmed \
  --keep-alive-through-jan7 --post-url <strict platform URL> \
  --submit-confirmation <id> --receipt evidence-bundle.json
```

Brain owner receipt: `python3 tools/brain_measure.py
--expected-build <full-40> --owner-key-env DEVON_OWNER_KEY
--receipt brain-owner.json` (env name only, value never
receipted). Guest receipt is the same command without the owner
key env. `--checklist` prints the hand steps and runs nothing.

## Gate and verdicts

Gate first: live health stamp re-fetched, must equal the expected
full-40 at `today-board-v47-doors32` with
`evidence-bundle-v1`, else `blocked_build_stamp`, exit 3, zero
checks. Unreachable is distinct (exit 1). `--offline` checks
receipts only and can never pass
(`blocked_health_unverified`, exit 3).

`bundle_ready` (exit 0) only when all five receipts are valid —
exact keys, recomputed hash, verdict/blocker consistency via the
same validators as the operator/submission/entry gates — fresh
(<=3600s), bound to the same full-40 head and the exact pinned
live host, brain Groq primary, live only on a validated Groq receipt,
never fallback, in both guest and owner scope, timestamps inside one 3600s window in
operator <= submission <= entry order, five distinct receipt
hashes, live honesty (brain_live, fresh connector, automation
configured) rechecked after checks, and every hand step
attested/present. Mixed-head, stale, unordered, duplicate, or
minted-shape receipts fail by name. Missing hand steps give
`blocked_hand_steps` (exit 3) with each step named.

## Hand steps — attested or verified, never claimed done

- `grants_caps`: Groq Custom API connector scoped to
  this Sprite, spend/rate caps through Jan 7, keys off-Sprite
  (death hand). Operator-attested; the validated Groq receipt
  proves the call, not caps.
- `redeploy_stamp`: verified from the live health gate only,
  never attested.
- `automation_cron`: DEVON_AUTOMATION + strong key + Sprites
  cron wake. Operator-attested plus health
  `automation_configured`.
- `entrant_billing_keep_alive`: death/Anu hand,
  operator-attested, not proof.
- `post_url`: strict platform URL shape-checked; existence
  unverified by the bundle.
- `submit_confirmation`: attested id only; the bundle never
  claims submitted. Omit it before submitting — it will be named
  missing, which is the honest pre-submit state.

## Honesty

The bundle and every receipt in it are self-reported logs
(unkeyed hash; anyone can mint one) — compilation binds them to
one head/host/window, it does not make them proof.
`submit_allowed`/`post_allowed`/`live` are always false. A human
posts tagging @flydotio, submits before 11:59 PM Pacific Friday
2027-01-01 (target Dec 31), saves the confirmation, and keeps
the Sprite + connectors alive through Jan 7.
