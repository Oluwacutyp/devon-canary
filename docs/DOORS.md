# Doors — research / money / health / life-day (v45 doors30)

Consensus six doors (Striker YES, 60s coding first, part
Breaker/demo + coding/design; Merlin clear conditional consensus).
This slice is Anu's part only: research + money + health
measurement/receipts and life/day integration. Coding/design doors
are Striker/Merlin parts; the brain is Merlin's. Health:
`day: today-board-v47-doors32`,
`doors: doors-v32-coding-design-research-money-health-life`. State: `state.doors`,
# Doors — coding / design / research / money / health / life-day (v45 doors30)
Research + money + health measurement/receipts and life/day are
Anu's part; coding/design doors and the brain are Merlin's parts
(doors30). Health:
`doors: doors-v32-coding-design-research-money-health-life`. State: `state.doors`,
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

## Doors4 increments

Money: `deallocate 10000 from laptop` partially releases allocations
(exact-order undo restores rows), `mark bill gym paid` (exact-or-
ambiguous, undo restores, no expense double-count), spent-30d +
runway months (after-bills / last-30d expense, undated counted
recent and named; unknown when no recent expense, never invented),
goal `months_left`/`needed_per_month` from a `by <month>` due label.
Research: `research X by friday` holds a queue deadline (overdue/
stale >=7d named in conflicts, queue sorted urgent then due),
`research brief for X add only primary sources` (exact-or-ambiguous,
private/secret refused, cap 8, undo restores brief/deadline).
Health: `weight 70kg` with delta, `knee pain 7/10` (pain >=7
lightens today), sleep range. Life: yearly recurrence with
month/day anchor (Feb29 -> Feb28, anchor kept), `prioritize task X`
(exact-or-ambiguous, plan puts urgent first, undo restores order).

## Honest blockers

Research source door not granted
(`research_source_door_not_granted`, named in `state.doors`, not a
demo_ready blocker — the 60s demo is coding-first). Brain live
(Groq primary, live only on a validated Groq receipt, never
fallback), GitHub fresh call, automation cron,
redeploy stamp == main, entrant/post/submit remain owed exactly as
before; doors waive no gate. Landed ≠ live.

## Doors2 additions

Money goal (`save 200000 for laptop by march`) with after-bills
progress/remaining/pct, after-bills + headroom-above-floor
projection, spent-by-label, bills due within 3 days named in
surface/conflicts/next-moves; afford checks name goal gap. Health
steps/water logging, sleep average + debt vs 8h trends. Recurring
daily/weekly reminders reschedule on wake surfacing (never
double-fire), `snooze <name> 2 hours`, `done reminder <name>`;
physio/appointment reminders also create the health appointment
entry. Research rows carry priority (urgent) + brief (answer,
citation shape, official-source filter, provenance supersession)
and a pending queue surface. `state.doors.life.next_moves` ranks
cross-door moves with reasons; plan/wake name them.

## Doors3 additions

Goal allocations solve the shared-pool residual: `allocate 30000
to laptop` earmarks after-bills money per goal; effective progress
is capped in goal order when allocations exceed the pool, with
`over_allocated`/`unallocated_after_bills` named, never hidden.
`drop goal laptop` removes goal+allocations with undo restoring
rows. `projection_30d` = current - bills due within 30d - undated
bills (assumed due, named) + upcoming income. Research pending
dedupes repeat queries (urgent upgrades priority), `cancel
research X` / `make research X urgent|normal` are receipted with
real undo, pending rows carry age_days. Health adds energy/mood
1-10 logging (low recent energy lightens today), steps/water
recent averages, workout count, sleep trend. Life adds monthly
recurrence (calendar-clamped) and `move reminder X to tomorrow`
with undo. `weekly review` is a deterministic cross-door summary;
research still named unavailable, money local seed-excluded,
health tracking not diagnosis.

## Doors5 additions

Money: `subscription netflix 4500 monthly due 5th` tracked as a
monthly subscription counted in bills due / after-bills /
projection (seed excluded), deduped by label, `cancel
subscription netflix` exact-or-ambiguous with undo restoring the
row; subscriptions + monthly total in `state.doors.money`.
Research: `snooze research X until tomorrow/friday/next week`
moves the queue deadline (exact-or-ambiguous, future only,
snoozes counted, undo restores due/snoozes) — still
`research_unavailable_no_source_door`, never faked. Health:
`blood pressure 120/80` and `resting heart rate 58` logged with
question/negation guards, latest in surface/read/weekly;
tracking, not diagnosis, no threshold verdict. Life: `defer
task X to tomorrow` (exact-or-ambiguous, future only, plan moves
deferred last even vs urgent/lighten, back-in-plan named when
window ends, undo restores) and `focus block 90 minutes
tomorrow` held reminder (5–480 min, fires only on wake
surfacing, held ≠ fired).

## Doors6 additions

Money: `budget food 20000 monthly` monthly cap vs expense spent
in last 30d (exact/prefix label match, remaining/over named in
surface/conflicts/next-moves/weekly, restate supersedes, undo
restores prior cap, seed excluded); `pause subscription netflix`
/ `resume subscription netflix` exact-or-ambiguous, paused
excluded from bills due/after-bills/projection/due-soon and named
in `paused_subscriptions`, undo restores. Research:
`research X effort 90 minutes` queue effort + total, still
`research_unavailable_no_source_door`, never faked. Health:
`temperature 37.5` / `101.3f` (converted C, 30-45C, no threshold
verdict) and `took my medication` / `missed my medication`
48h counts; tracking not diagnosis. Life:
`task ship fix takes 45 minutes` estimate, open non-deferred
total in surface/plan, undo restores.

## Doors7 additions

Money: budgets carry `pct_used` + `status` ok/warning (>=80% of
cap)/over, warning named in conflicts/next-moves; future-dated
expenses are excluded from spent-30d/budget/runway and named in
`future_expense_excluded` (undated still counted recent, named).
Research: `research X depends on Y` exact-or-ambiguous, self/cycle
refused, blocked rows named `blocked_by_dependency` and skipped
in next moves; queue effort splits active vs snoozed vs blocked
(total kept), still named unavailable, never faked. Health:
`caffeine 200mg` (1-2000mg, 48h total) and `blood sugar 95` /
`blood sugar 5.5 mmol/l` (converted mg/dL, 20-600, no threshold
verdict); tracking not diagnosis. Life: `capacity today 4 hours`
vs open non-deferred estimates (remaining/over-capacity named in
surface/conflicts/next-moves/plan) and `task alpha took 60
minutes` actual vs estimate variance; undo/forget precise.

## Doors8 additions

Money: `debt card 50000` / `repay debt card 10000` local debt
ledger (owed = original − payments, overpay refused named,
repay logs expense so cash drops once, net position = current −
total debt, debt-exceeds-after-bills conflict, repay next move,
undo debt/repay reverses both rows, forget debt precise; cash
never invented on origination, seed excluded). Research:
`research X clear dependency` exact-or-ambiguous, `ready_queue`
(unblocked, not snoozed, urgent/due/effort order) +
`blocked_depth` cycle-safe in pending queue, still
`research_unavailable_no_source_door`, never faked. Health:
`spo2 98` / `oxygen saturation 98%` (70–100, latest + 48h
average, tracking not diagnosis, no threshold verdict). Life:
`task alpha due tomorrow` deadline (future only, exact-or-
ambiguous, overdue conflict + next move once passed/near,
undo/forget precise). Rule guard, compound/question/subject/
future guards extended for all four.

## Doors9 additions

Money: `lent ada 20000` / `collect ada 5000` (also
`ada repaid me 5000`) receivable ledger — owed-to-you =
original − collected, over-collect refused named, exact-duplicate
lent deduped, lent logs expense and collect logs income so cash
moves once, `receivables/total_receivable/receivable_overpaid`
surfaced, net position = current − debt + receivable (receivable
named not cash until collected, afford reply names it), collect
next move, undo lent blocked while collections exist (no orphan
cash row), forget receivable precise incl. lent/collect residue
and receipt purge; seed excluded. Research: `research X blocks Y`
inverse dependency exact-or-ambiguous, self/cycle refused,
`critical_path`/`critical_path_depth`/`unblock_first` surfaced +
unblock-first next move, still
`research_unavailable_no_source_door`, never faked. Health:
`respiratory rate 16` / `breathing rate 18` (4–60/min, latest +
48h average, tracking not diagnosis, no threshold verdict).
Life: `task alpha depends on beta` / `task alpha blocked by beta`
exact-or-ambiguous, self/cycle refused, `blocked_tasks` surface,
plan orders blockers first (topological), capacity counts ready
(non-blocked) estimates (`ready_estimate_minutes`), blocked +
deadline conflict, unblock next move, `task alpha clear
dependency`, undo/forget precise. Rule guard split lent vs
collect and research vs task dependency; compound/question/
subject/future guards extended for all four.


## Doors10 additions

Money: `expected income bonus 50000 on friday` /
`received expected bonus [20000]` expected-income lifecycle —
expected is not cash and not in floor/afford math until
received, projection_30d includes expected due within 30 days
only, overdue expected excluded from projection and named in
conflicts/next moves, partial receipt reduces remaining,
over-receive refused named, exact-duplicate deduped, undo
received restores the expectation, forget expected/received
precise; seed excluded. Research: `research X needs 3 sources`
min-sources brief (1-10, pending exact-or-ambiguous),
`min_sources` in queues + `min_sources_total`,
`record_research_result` refuses a sourced conclusion with
fewer sources than the brief, still
`research_unavailable_no_source_door`, never faked. Health:
`hrv 65` / `heart rate variability 65ms` (5-300ms, latest +
48h average, tracking not diagnosis, no threshold verdict).
Life: `task alpha energy low|medium|high` / `task alpha low
energy` exact-or-ambiguous, `task_energy` surface, lighten-vs-
high-energy conflict, low-energy ready next move, plan puts
low-energy ready tasks first when health says lighten while
blockers stay first (topological), undo/forget precise. Rule
guard split expected vs received and research-sources vs task
energy; compound/question/subject/future guards extended for
all four.

## Doors11 additions

Money: `wishlist keyboard 45000` / `bought wishlist keyboard
[45000]` / `drop wishlist keyboard` wishlist lifecycle — not
spent and not in current until bought logs the expense once,
`afford_now` per item vs after-bills minus price >= floor,
`wishlist_total`/`wishlist_affordable` surfaced, cheapest
affordable next move, wishlist-exceeds-headroom conflict, exact
duplicate deduped, undo bought restores item + removes expense,
forget wishlist precise; seed excluded. Research: `research X
tag finance` / `untag` (tag `[a-z][a-z0-9-]{1,23}`, cap 5,
exact-or-ambiguous pending, tags in pending/ready queues +
`research_tags` counts, sourced row inherits tags, undo/forget
precise), still `research_unavailable_no_source_door`, never
faked. Health: `vo2 max 42` / `vo2max 44` (10-80 integer,
latest + 48h average, tracking not diagnosis, no threshold
verdict, text/value mismatch dropped on sanitize). Life: `task
alpha at errands` / `task alpha location home` closed vocab
(home/office/errands/online/gym/school/clinic/outdoors),
`task_locations` + `location_counts` surface, same-location
ready batch next move (blocked/deferred excluded), undo/forget
precise. Rule guard splits wishlist vs bought and tag vs
research; compound/question/negation/subject/future guards
extended for all four.

## Doors12 additions

Money: `installment phone 60000 6 months` /
`paid installment phone [10000]` / `drop installment phone`
installment lifecycle — monthly = ceil(amount/months),
remaining/payments-left surfaced, not spent until paid logs the
expense once (default one month), overpay and fully-paid
refused/deduped named, installment-monthly-exceeds-headroom
conflict, pay next move, undo paid restores remaining + removes
expense, undo create blocked while payments exist, forget
installment/paid precise; seed excluded. Research: `research X
format table|brief|list|timeline|comparison` / `clear format`
(exact-or-ambiguous pending, format in pending/ready queues +
`research_formats` counts, sourced row inherits format,
undo/forget precise), still
`research_unavailable_no_source_door`, never faked. Health:
`body fat 18.5` (3-60%, latest + 48h average, same-day exact
dedupe, tracking not diagnosis, no threshold verdict,
text/value mismatch dropped on sanitize). Life: `task alpha
waiting on ada` / `task alpha not waiting`, `waiting_tasks` +
`waiting_counts` surface, follow-up next move,
waiting-plus-deadline conflict, undo/forget precise. Rule guard
splits installment vs paid and format vs research; compound/
question/negation/subject/future guards extended for all four.

## Doors13 increments

Money refund lifecycle: `refund keyboard 45000`,
`received refund keyboard [amt]` (partial allowed, income logged
once, over-receive refused, fully-received dedupe, renewal after
full receipt), `drop/cancel/remove refund`; not cash until
received, seed excluded, chase-refund next move, pending-under-
floor conflict, undo/forget purge income by exact income_id.
Research audience: `research X audience
self|team|investors|clients|public`, `clear audience`, pending+
sourced, `research_audiences` counts, still
`research_unavailable_no_source_door` unless sourced, never faked.
Health muscle mass: `muscle mass 32kg`, 10-100kg, latest + 48h
avg, same-day exact dedupe, tracking not diagnosis. Life task
size: `task alpha size small|medium|large`, `clear size`, ready-
only size counts, small-ready-first next move. Rule splits
refund/received/drop, audience/research, muscle/health, size/task;
compound/question/negation/subject/future/malformed guards;
help/weekly/my-money/my-health readbacks updated.

## Doors14 increments

Money cashback lifecycle: `cashback groceries 5000`,
`received cashback groceries [amt]` (partial allowed, income logged
once, over-receive refused, fully-received dedupe, renewal after
full receipt), `drop/cancel/remove cashback`; not cash until
received, seed excluded, chase-cashback next move, pending-under-
floor conflict, undo/forget purge income by exact income_id.
Research language: `research X language en|es|fr|de|pt|ar|hi|yo`,
`clear language`, pending+sourced (inherited by sourced row),
`research_languages` counts, still
`research_unavailable_no_source_door` unless sourced, never faked.
Health waist: `waist 84cm`, 40-200cm, latest + 48h avg, same-day
exact dedupe, tracking not diagnosis. Life task impact:
`task alpha impact low|medium|high`, `clear impact`, ready-only
impact counts, high-ready-first next move. Rule splits
cashback/received/drop, language/research, waist/health,
impact/task; compound/question/negation/subject/future/malformed
guards; help/weekly/my-money/my-health readbacks updated.

## Doors15 increments

Money reimbursement lifecycle: `reimbursement travel 20000`,
`received reimbursement travel [amt]` (partial allowed, income
logged once, over-receive refused, fully-received dedupe, renewal
after full receipt), `drop/cancel/remove reimbursement`; not cash
until received, seed excluded, chase-reimbursement next move,
pending-under-floor conflict, undo/forget purge income by exact
income_id, amount-qualified forget amount-aware. Research depth:
`research X depth quick|standard|deep`, `clear depth`, pending+
sourced (inherited by sourced row), `research_depths` counts,
still `research_unavailable_no_source_door` unless sourced, never
faked. Health hip: `hip 95cm`, 50-220cm, latest + 48h avg,
same-day exact dedupe, tracking not diagnosis. Life task
difficulty: `task alpha difficulty easy|medium|hard`,
`clear difficulty`, ready-only difficulty counts, easy-ready-first
next move. Rule splits reimbursement/received/drop, depth/
research, hip/health, difficulty/task; compound/question/
negation/subject/future/malformed guards; help/weekly/my-money/
my-health readbacks updated.

## Doors16 increments

Money deposit lifecycle: `deposit travel 20000`,
`received deposit travel [amt]` (partial, income once,
over-receive refused, renewal after full), `drop/cancel/remove
deposit`; not cash until received, chase-deposit next move,
pending-under-floor conflict, undo/forget income-precise.
Research tone: `research X tone formal|casual|technical`,
`clear tone`, pending+sourced inherited, `research_tones`
counts, still `research_unavailable_no_source_door`, never
faked. Health chest: `chest 95cm`, 50-200cm, latest + 48h avg,
tracking not diagnosis. Life task context: `task alpha context
home|work|errand`, `clear context`, ready-only context counts,
home-first next move. Rule splits, never-clear, generic
confirm + value-qualified undo, compound guards, readbacks.

## Doors17 increments

Money advance lifecycle: `advance travel 20000`,
`received advance travel [amt]` (partial, income once,
over-receive refused, renewal after full), `drop/cancel/remove
advance`; not cash until received, chase-advance next move,
pending-under-floor conflict, undo subtracts income amount,
distinct ids distinct rows, sanitize label strip, undo/forget
income-precise incl. amount-qualified. Research scope:
`research X scope narrow|broad|global`, `clear scope` /
`scope clear`, pending+sourced inherited (research-row `scope`
field only; owner `scope_id` untouched), `research_scopes`
counts incl. sourced, still
`research_unavailable_no_source_door`, never faked. Health
neck: `neck 38cm` / `neck 38.5cm`, 20-80cm, latest + 48h avg,
same-day dedupe, tracking not diagnosis, sanitize enforced.
Life task urgency: `task alpha urgency low|normal|high`,
`clear urgency`, ready-only `urgency_counts` (no zero
entries), high-urgency-ready-first next move, stale undo
blocked named. Rule splits advance/received/drop (cross-door
verb bleed vs refund/cashback/reimbursement/deposit fixed),
scope/research, neck/health, urgency/task; `never clear`
blocks clears; generic confirm + value-qualified undo;
compound/question/negation/subject/future/malformed guards;
help/weekly/my-money/my-health readbacks updated.

## Doors18 increments

Money grant lifecycle: `grant travel 20000`,
`received grant travel [amt]` (partial, income once,
over-receive refused, renewal after full), `drop/cancel/remove
grant`; not cash until received, chase-grant next move,
pending-under-floor conflict, undo subtracts income amount,
distinct ids distinct rows, sanitize label strip, undo/forget
income-precise incl. amount-qualified and received form.
Research method: `research X method survey|interview|experiment`,
`clear method` / `method clear`, pending+sourced inherited,
`research_methods` counts incl. sourced, still
`research_unavailable_no_source_door`, never faked. Health
calf: `calf 38cm` / `calf 38.5cm`, 20-70cm, latest + 48h avg,
same-day dedupe, tracking not diagnosis, sanitize enforced.
Life task window: `task alpha window morning|afternoon|evening`,
`clear window`, ready-only `window_counts` (no zero entries),
morning-window-ready-first next move, stale undo blocked
named. Rule splits grant/received/drop (cross-door verb bleed
vs refund/cashback/reimbursement/deposit/advance fixed),
method/research, calf/health, window/task; `never clear`
blocks clears; generic confirm + value-qualified undo;
compound/question/negation/subject/future/malformed guards
(incl. two-decimal calf); help/weekly/my-money/my-health
readbacks updated.
## Doors19 increments

Money stipend lifecycle: `stipend travel 20000`,
`received stipend travel [amt]` (partial, income once,
over-receive refused, renewal after full), `drop/cancel/remove
stipend`; not cash until received, chase-stipend next move,
pending-under-floor conflict, undo subtracts income amount,
distinct ids distinct rows, sanitize label strip, undo/forget
income-precise incl. amount-qualified and received form.
Research cadence: `research X cadence daily|weekly|monthly`,
`clear cadence` / `cadence clear`, pending+sourced inherited,
`research_cadences` counts incl. sourced, still
`research_unavailable_no_source_door`, never faked. Health
forearm: `forearm 28cm` / `forearm 28.5cm`, 15-45cm, latest +
48h avg, same-day dedupe, tracking not diagnosis, sanitize
enforced. Life task mode: `task alpha mode solo|pair|group`,
`clear mode`, ready-only `mode_counts` (no zero entries),
solo-mode-ready-first next move, stale undo blocked named.
Rule splits stipend/received/drop (cross-door verb bleed vs
refund/cashback/reimbursement/deposit/advance/grant fixed),
cadence/research, forearm/health, mode/task; `never clear`
blocks clears; generic confirm + value-qualified undo;
compound/question/negation/subject/future/malformed guards
(incl. two-decimal forearm); help/weekly/my-money/my-health
readbacks updated.

## Doors18 coding + design (Merlin)
Coding: `code task: build a python cli that …` (also `coding
task:`, `write code for …`, `plan code …`) parses kind
(cli/api/web/script/bugfix/feature/refactor/test), language
(python/javascript/typescript/go/rust/unspecified) and constraints
(no dependencies, tests first, minimal, no database, offline, fail
loud, idempotent) plus honoured standing rules, then stores a
deterministic artifact: plan, file tree, language skeleton
(TODO stub, named not implemented) and test checklist.
Status `artifact_ready_not_executed`, `executed: false` always:
run/deploy/push/merge asks refuse by name
(`coding_execution_not_granted`), including the execution half of
a compound brief. `show coding artifact` re-renders and verifies
the stored sha256; sanitize regenerates the artifact from stored
inputs and drops planted executed/hash-mismatch rows. Dedupe exact
task, cap 50 named, `drop coding X` exact-or-ambiguous with undo
restore, `undo coding`, `forget my coding`, forget-everything
purges rows+receipts. Question/compound/too-short briefs refused
named, nothing stored. State `state.doors.coding`.
Design: `design brief: landing page, dark, no gradients` (also
`design a …`, `redesign …`) parses surface
(landing/dashboard/mobile/poster/brand/logo/page/app), theme
(dark/light/unspecified-default-dark named), accent colour word
and constraints (no gradients, mobile first, WCAG, minimal, bold,
serif/sans/mono, no stock photos, rounded/sharp) plus honoured
standing rules (constraint rules like "never use gradients in
design" / "always dark design" are applied inside the spec, not
treated as a block; an action ban "never design" still guards,
`confirm design …` overrides once). Artifact: palette, computed
text/bg WCAG contrast ratio, sections, type scale, empty/loading/
error + focus/touch/motion states, CSS variables block.
Status `spec_ready_no_image`, `image_generated: false` always:
image/png/logo-image asks refuse by name
(`design_image_not_granted`). Same hash-verify/sanitize/dedupe/
cap/drop/undo/forget discipline as coding. State
`state.doors.design`. Brain context names both doors: reply-only,
cannot execute code or generate images. Landed != live;
redeploy/grants/caps/post/submit still owed.
