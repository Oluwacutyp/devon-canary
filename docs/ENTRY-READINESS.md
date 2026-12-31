# Hack-mas entry readiness — final composition gate

Prep only, dry-run only. Nothing here has been deployed, posted,
submitted, signed up for, or paid for. `tools/entry_readiness.py`
composes the operator receipt, submission-rehearsal receipt,
packet/post/form docs, explicit attestations, and deadline;
it never deploys/posts/submits (`submit_allowed`/`post_allowed`/
`live` always false).

**Deadline: submit before 11:59 PM Pacific, Friday 2027-01-01**
(target Dec 31). Keep Sprite + connector alive through Jan 7.
One entry per developer; sanctioned/export-controlled exclusions
apply. Entrant/billing are death/Anu hand steps, attested
explicitly — attestation is operator-attested, never proof.

- Head at packaging: <FILL:exact-landed-main-full-40> — exact
  landed main full-40 at submission time; live Sprite must run it
  (`DEVON_BUILD_SHA` full-40, `build_exact: true`,
  `day: today-board-v47-doors32`, `entry: entry-readiness-v1`,
  `mock: false`). Landed ≠ live.
- Honest brain: Gemini primary / Groq fallback (grants + caps
  owed, death hand; Groq proven on last verified live build
  only, current live unproven while hosting gate returns 402);
  connector gateway-cached until fresh call proven. Named,
  never dressed.

## Dry-run command

```sh
python3 tools/entry_readiness.py \
  --expected-build <full-40 main head fetched at run time> \
  --operator-receipt operator.json \
  --submission-receipt submission-rehearsal.json \
  --entrant-confirmed --billing-confirmed \
  --keep-alive-through-jan7 \
  --receipt entry-readiness.json
python3 tools/entry_readiness.py --checklist  # runs nothing
```

Gate first: blocked stamp = zero checks, exit 3. `--offline`
can never pass. `entry_ready` only on pinned host binding for
base + both receipts, operator `demo_ready: true` no blockers,
submission `rehearsal_pass` fresh/hash-valid, packet/post/form
checks pass, strict platform post URL, all attestations, before
deadline. Receipt is a self-reported log, never proof alone.

## Hand steps, in order

1. Redeploy exact head; operator pass `demo_ready: true`;
   submission rehearsal `rehearsal_pass`.
2. Fill every FILL in packet + rehearsal doc; record 60s demo;
   post tagging @flydotio; save post URL; re-run rehearsal.
3. Attest entrant/billing/keep-alive; run entry readiness.
4. Only `entry_ready`: human submits at https://fly.io/hackmas/
   before deadline with code/demo/description; save confirmation.
5. Keep alive through Jan 7; watch entrant email Jan 4–7.

Final compiler: `docs/EVIDENCE-BUNDLE.md` + `tools/evidence_bundle.py` (v15-doors-evidence) after entry readiness; compiles operator+submission+entry+brain guest/owner receipts, hand steps named missing never claimed done; prep only, never deploys/posts/submits.

Doors (v15): `docs/DOORS.md` — research named-unavailable until source door granted, money/health local deterministic, reminders fire only on wake; doors waive no gate.
