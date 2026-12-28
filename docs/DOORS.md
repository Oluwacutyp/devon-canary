# Doors — research / money / health / life-day (v15)

Consensus six doors (Striker YES, 60s coding first, part
Breaker/demo + coding/design; Merlin clear conditional consensus).
This slice is Anu's part only: research + money + health
measurement/receipts and life/day integration. Coding/design doors
are Striker/Merlin parts; the brain is Merlin's. Health:
`day: today-board-v15-doors-evidence`,
`doors: doors-v1-research-money-health-life`. State: `state.doors`,
`state.today.doors`, `state.proof.doors`, `state.judge_run.doors`.
Every door action is receipted (hash-chained, HMAC) with real undo;
forget-everything purges all door state; scopes are isolated.

## Research door — named unavailable, never dressed

No source/fetch door is granted yet, so `research …` refuses by
name: `research_unavailable_no_source_door`. The question is logged
with a receipt (`undo research` removes it); no conclusion is
stored and no brain guess is dressed as researched. Queries
carrying a private identity fact are refused
(`research_query_private_fact`) and not logged. An
"only official docs/sources" standing rule is stored and named as
the source filter for when a door is granted. The sourced shape is
ready for the connector grant (death's hand):
`record_research_result(me, query, sources, conclusion)` validates
https URL + title + fetched-at + sha256 quote hash per source
before storing, and stores the conclusion as a fact with
`source: research`, superseding the prior research conclusion on
the same query.

## Money door — local deterministic ledger

`money balance 120000`, `income salary 200000`,
`bill rent 80000 due 3rd`, `expense keyboard 45000`,
`money floor 50000` / "never let me go under 50000",
`can I buy the keyboard 45000 without dipping under 50k`,
`my money`. Arithmetic is deterministic code, never brain math:
current = latest balance + income − expense; affordability
subtracts purchase and bills due, then compares to the floor, with
every input named in the reply and receipt. The 2500 play-seed
credits are explicitly excluded from real-money math and named;
no bank connector is claimed; with no taught balance the door
refuses to invent one (`money.insufficient-data`). `undo money`
removes the latest entry. Secret-shaped account numbers are
refused by the existing secret guard before storage.

## Health door — tracking, not diagnosis

`slept 5 hours, knee hurts, adjust today and remind me physio
Thursday` logs sleep + symptom + appointment in one messy ask,
creates the appointment reminder, and lightens today when sleep
< 6h or a symptom is logged. `my health` shows the log and the
adjustment. Diagnosis/treatment asks get the named boundary:
"I track, I don't diagnose — here's your log to show a clinician."
Trends come only from real entries; nothing is invented.
`undo health` removes the latest entry; forget purges the log.

## Life/day door — due reminders, wake surfacing, conflicts

Reminders parse due times in the user's timezone (`tomorrow`,
weekday, `in 2h`, `at 15:30`, `YYYY-MM-DD`). A reminder is held,
not fired, until a wake (manual "run my morning now" or the
automation cron door) actually surfaces it — only then is
`surfaced_at` stamped and the wake receipt names what surfaced.
The today board names due/upcoming reminders without firing them.
`plan my day` receipts a plan, moves workout/gym tasks after other
tasks when health says lighten, and names conflicts (same-hour
reminders, lighten-vs-workout, physio rule, money floor breach);
`undo plan` restores the prior task order. Conflicts are named,
never hidden; no calendar events are invented.

## Honest blockers

Research source door not granted
(`research_source_door_not_granted`, named in `state.doors`, not a
demo_ready blocker — the 60s demo is coding-first). Brain live
(both Gemini/Groq legs), GitHub fresh call, automation cron,
redeploy stamp == main, entrant/post/submit remain owed exactly as
before; doors waive no gate. Landed ≠ live.
