# Judge demo script + operator checklist (doors18, brain landed)

One walk, in order: gate → six doors → brain probe/fallback →
proof. Converges `docs/DOORS.md`, `docs/BRAIN-FALLBACK.md`,
`docs/OPERATOR-RUNBOOK.md`, `docs/SUBMISSION-PACKET.md` — those
stay source of truth for their organs; this file is only the
ordered tap script. **Landed ≠ live.** At packaging the Sprite
still runs a stale build (`blocked_build_stamp`, exit 3,
`demo_ready: false`): do not record, post, or submit from this
script until the gate below passes on the live URL. Nothing here
deploys, posts, submits, or pays.

## 0. Gate first (operator, off camera)

1. Fetch GitHub main head (full-40) at run time; never reuse a
   head from this file or any packet.
2. Redeploy the Sprite to that exact head; env names only:
   `DEVON_BUILD_SHA=<full-40>`, `DEVON_OWNER_KEY`,
   `DEVON_RECEIPT_KEY`, `DEVON_CANARY`, `DEVON_MOCK` unset.
3. Grants (owner hand): Gemini primary + Groq fallback Custom
   API connectors + GitHub, scoped to this Sprite, spend caps,
   keys off-Sprite; then `DEVON_BRAIN=1`
   (`docs/BRAIN-FALLBACK.md`). Automation:
   `DEVON_AUTOMATION=1` + strong key + Sprites cron wake.
4. Confirm `GET /api/health`: `build_sha` == main full-40,
   `build_exact: true`, `mock: false`,
   `day: today-board-v32-doors18`.
5. One command, exit 3 = stop, zero stages ran:
   `python3 tools/operator.py --base https://devon-canary-camdj.sprites.app --expected-build <full-40> --receipt operator.json`
   (live_walk → demo_evidence → rehearse → brain_measure both
   legs; aggregate pass + `demo_ready: true`, no blockers, is
   the only record/post/submit licence).
6. Open `?demo=1` fresh guest. Never run this in owner home;
   owner key off camera. Canonical 60s beats (`demo script`
   chat / `state.demo_script`) run inside this walk at beats
   1/6/7; the doors are the extended cut, not a second demo.

Honest blocked states, say them on camera, never dress them:
stale stamp `blocked_build_stamp` · brain legs missing
`blocked_brain_not_live` / one leg `blocked_fallback_not_proven`
· research `research_unavailable_no_source_door` · coding run
`coding_execution_not_granted` · design image
`design_image_not_granted` · reminder held until wake, not
fired · manual morning named manual until cron recorded.

## The walk (exact say-lines, expected receipt)

Every door action lands a hash-chained receipt with real undo;
show the receipt strip after each beat. A beat with no receipt
did not happen — name the miss, do not improvise.

1. **Teach (memory under the doors)** — `my name is Ada,
   remember that rent is the 1st` → identity + fact with
   provenance. Then `no — rent is the 3rd, and never comment
   without asking` → superseded 1st→3rd, history kept; extra
   `comment on that issue` is rule-blocked.
2. **Coding** — `code task: build a python cli that renames
   files, no dependencies, tests first` → deterministic
   artifact: plan, file tree, skeleton (TODO stub, named not
   implemented), test checklist, status
   `artifact_ready_not_executed`, `executed: false`.
   `show coding artifact` re-renders + verifies sha256.
   Asking to run/push it refuses `coding_execution_not_granted`
   — that refusal is the beat, not a failure.
3. **Design** — `never use gradients in design`, then
   `design brief: landing page for a bakery, dark` → spec:
   palette, computed WCAG contrast, sections, type scale,
   states, CSS variables; standing rule honoured inside the
   spec; status `spec_ready_no_image`,
   `image_generated: false`. Image ask refuses
   `design_image_not_granted`.
4. **Research** — `research fly sprites connectors only
   official docs` → named refusal
   `research_unavailable_no_source_door`, question logged with
   receipt (`undo research` removes it), no conclusion stored,
   no brain guess dressed as researched. When the source door
   is granted this beat flips to sourced conclusion (https URL
   + title + fetched-at + quote hash per source) — until then
   the honest refusal IS the demo.
5. **Money** — `money balance 120000`, `bill rent 80000 due
   3rd`, `money floor 50000`, then `can I buy the keyboard
   45000 without dipping under 50k` → deterministic arithmetic
   (never brain math), every input named in reply + receipt,
   2500 play-seed excluded and named, no bank claimed.
   `undo money` reverses the latest entry for real.
6. **Health + life/day** — `slept 5 hours, knee hurts, adjust
   today and remind me physio Thursday` → sleep + symptom +
   appointment logged, today lightened, reminder held until
   wake. `add task: ship the fix`, then `run my morning now`
   → reminder surfaces only now (`surfaced_at` stamped, wake
   receipt names it), next move from real state, conflicts
   named. Diagnosis ask gets: "I track, I don't diagnose."
7. **Brain probe + fallback** — `brain status` (chain
   gemini→groq, legs, caps), `brain probe` → fresh signed
   `brain.provider` receipt, chain `["gemini"]`, usage +
   latency named; `brain probe fallback` → Gemini really
   attempted and rejected, Groq answers, chain
   `["gemini", "groq"]`. Deterministic doors above already
   won before the brain was consulted; brain is reply-only,
   executes no writes, cap checked before any call. No fresh
   leg = `brain_not_live` stays named — a key's presence
   earns nothing.
8. **Proof** — `show proof` → chain valid, tamper copy
   caught, blockers named, no key values. Stamp==main is
   proven by the operator/live_walk full-40 compare from
   step 0, never by the drawer alone.

Optional extras after the walk: tool-birth (fixture data never
called fresh), judge sabotage. Forget-everything purges all
door state — show it only in a throwaway guest.

## Submission copy — DO NOT PASTE until live proof

Gated: paste nothing below until step 0 passes live
(`demo_ready: true`, both brain legs fresh, post URL saved,
`tools/submission_rehearsal.py` = `rehearsal_pass`, then
`docs/ENTRY-READINESS.md` + `tools/evidence_bundle.py`
compile clean). Refresh head/test-count at packaging from
GitHub main + `python3 -m unittest discover -s tests`;
never reuse numbers from this file. Deadline: submit before
11:59 PM Pacific Fri 2027-01-01 (target Dec 31); keep the
Sprite alive through Jan 7.

Draft (refresh, then paste): "Devon does your day from a Fly
Sprite — coding, design, research, money, health and life-day
doors on one screen, every action receipted and undoable,
corrections becoming standing rules, Gemini-primary/
Groq-fallback brain with both legs receipted, and honest
named refusals where a grant is still owed. @flydotio"

Final gates stay: `docs/ENTRY-READINESS.md`,
`docs/EVIDENCE-BUNDLE.md`, `docs/SUBMISSION-REHEARSAL.md`.
This script waives none of them.
