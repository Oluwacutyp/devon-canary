# Operator runbook — redeploy + one-command gate

Prep only. Nothing here deploys, posts, submits, signs up, or pays.
Every hand step is death/Anu (grants/cron: death/Merlin). Landed ≠
live: the Sprite must run the exact landed main head before any
demo/post/submit.

## One command (after redeploy)

```sh
python3 tools/operator.py \
  --base https://devon-canary-camdj.sprites.app \
  --expected-build <full-40 main head fetched at run time> \
  --receipt operator.json
python3 tools/operator.py --checklist   # print checklist, run nothing
python3 tools/unblock.py --plan          # 402 unblock steps, run nothing
python3 tools/unblock.py --expected-build <full-40>  # read-only gate check
```

Gate first, once: health `build_sha` == expected full-40,
`build_exact: true`, `mock: false`, `day: today-board-v47-doors32`,
`operator: operator-runbook-v2-brain-stage`,
`submission: submission-rehearsal-v2-brain-stage`. Blocked stamp → verdict
`blocked_build_stamp`, exit 3, **zero stages run**. Unreachable →
exit 1, zero stages. Only then, in order: `live_walk` →
`demo_evidence` → `rehearse`, same base + expected build, stamp
re-fetched after stages (mid-run redeploy invalidates the pass).
Aggregate pass requires every stage pass; `demo_ready` additionally
requires all stages `demo_ready` with no blockers. Pass with
blockers named is not demo_ready. Brain runtime + coding/design doors have landed (doors18);
**`demo_ready` is still false live** until redeploy to exact
main, the Groq grant+caps, and the automation cron land —
aggregate pass with blockers named is today's ceiling, named
not dressed. Ordered judge walk: `docs/JUDGE-DEMO.md`.

Receipt honesty: self-reported log — unkeyed hash detects accidental
edits only, anyone can mint one, never proof alone.
`live_proven` only for the pinned Sprite host with all stages
passing; localhost is `local_proven`; other https is
`unverified_host`. Expected build is operator-attested: source it
from GitHub main at run time, never from a stale packet/receipt.

## Redeploy checklist (operator hand steps)

0. Hosting gate first: if the pinned host answers HTTP 402, only
   the hosting account admin resolves it — no code/redeploy fixes
   402; operator verdict `blocked_billing`, zero stages, exit 3.
   No spend/deploy/post/submit until the gate clears. Exact
   unblock sequence once the admin hand step is done:
   a. Confirm gate cleared read-only: `GET /` and `GET /health`
      no longer 402 (any app response, even 404/401, means the
      edge gate is open; still-402 = stop, nothing else runs).
   b. Fetch GitHub main full-40 at run time (step 1); record the
      previously deployed full-40 from `/api/health` `build_sha`
      if exposed — that is the rollback target, never a packet.
   c. Redeploy that exact head; set env names only:
      `DEVON_BUILD_SHA=<full-40>`, `DEVON_OWNER_KEY`,
      `DEVON_RECEIPT_KEY`, `DEVON_CANARY`, automation pair
      (steps 3-5); `DEVON_MOCK` unset; values never in
      chat/receipts/logs.
   d. Health check: `GET /api/health` → `build_sha` == full-40,
      `build_exact: true`, `mock: false`; `GET /health` lite
      alias 200. Mismatch = stop, do not run stages.
   e. Run the one command above; exit 3 / blocked verdict =
      stop, no record/post/submit.
   f. Rollback on any failure after redeploy: redeploy the
      recorded previous full-40 with its matching
      `DEVON_BUILD_SHA`, re-check `/api/health` stamp exact,
      re-run operator gate against that head; if previous head
      is unknown, rollback is redeploy-current-main only and
      live stays unproven until a full gate pass.
   g. Only aggregate pass + `demo_ready: true` → step 8.
1. Fetch GitHub main head (full-40) at run time.
2. Redeploy the Sprite to that exact head.
3. Env names only (values never in chat/receipts):
   `DEVON_BUILD_SHA=<full-40>`, `DEVON_OWNER_KEY` (`DEVON_MOCK` unset),
   `DEVON_RECEIPT_KEY`, `DEVON_CANARY`.
4. Brain grant: Groq primary, live only on a validated Groq receipt,
   never fallback — Groq Custom API connector + GitHub, scoped,
   spend caps, keys off-Sprite. `brain_measure` is stage 4 of
   the operator gate: validated Groq receipt required, owner scope via
   `--owner-key-env NAME`.
5. Automation: `DEVON_AUTOMATION=1` + strong
   `DEVON_AUTOMATION_KEY` (≥32 mixed) + Sprites cron POSTing
   `/api/automation/wake` with header + fresh nonce
   (spec/verify: `tools/automation_readiness.py`,
   `docs/AUTOMATION.md`).
6. Restart; confirm `/api/health` stamp exact, mock false,
   `day: today-board-v47-doors32`.
7. Run the one command above. Exit 3 = do not record/post/submit.
8. Only aggregate pass + `demo_ready: true`: record 60s in
   `?demo=1` fresh guest (owner key off camera), fill packet +
   `docs/SUBMISSION-REHEARSAL.md`, dry-run
   `tools/submission_rehearsal.py` (blocked = zero/capped checks,
   exit 3), post publicly tagging @flydotio, save post URL,
   re-run rehearsal, only `rehearsal_pass` then submit before
   11:59 PM Pacific Fri 2027-01-01 (target Dec 31), save post +
   submission URLs, keep the Sprite alive through Jan 7.
   Entrant/billing are death/Anu hand steps.

In-app surface: `operator runbook` chat / `state.operator`
(plan only, `ran_in_app: false`, blockers named).

Final gate: `docs/ENTRY-READINESS.md` + `tools/entry_readiness.py` (doors18) after operator + submission rehearsal; prep only, never deploys/posts/submits.

Final compiler: `docs/EVIDENCE-BUNDLE.md` + `tools/evidence_bundle.py` (doors18) after entry readiness; compiles operator+submission+entry+brain guest/owner receipts, hand steps named missing never claimed done; prep only, never deploys/posts/submits.

Doors (v18): `docs/DOORS.md` — research named-unavailable until source door granted, money/health local deterministic, reminders fire only on wake; doors waive no gate.
