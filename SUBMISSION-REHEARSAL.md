# Hack-mas submission rehearsal — post drafts + form fields

Prep only, dry-run only. Nothing here has been posted, submitted,
signed up for, or paid for. Every hand step is death/Anu (entrant
identity/eligibility and billing through Jan 7 included).
`tools/submission_rehearsal.py` validates this file plus
`docs/SUBMISSION-PACKET.md` against the operator receipt; it never
posts or submits (`submit_allowed`/`post_allowed`/`live` always
false). Rehearsal pass is not submission; a human posts first,
saves the post URL, re-runs the rehearsal, then submits.

**Deadline: submit before 11:59 PM Pacific, Friday 2027-01-01**
(target Dec 31). Keep the Sprite alive through Jan 7 (prizes
announced Jan 4–7 by email). One entry per developer; sanctioned /
export-controlled exclusions apply. Entrant and billing confirmed
by death/Anu before submitting — named hand steps, never assumed.

- Head at packaging: <FILL:exact-landed-main-full-40> — fill with
  the exact landed main full-40 at submission time; never reuse a
  stale head. Live Sprite must run that head (`DEVON_BUILD_SHA`
  full-40, health `build_exact: true`,
  `day: today-board-v47-doors32`, `mock: false`) and
  `tools/operator.py` must aggregate-pass with `demo_ready: true`
  before record/post/submit. Landed ≠ live.
- Honest brain: Groq primary, live only on a validated Groq receipt, never fallback; no validated Groq receipt yet, deterministic routing +
  real tools, named on screen instead of faked (Merlin brain +
  connector grants owed, death hand). Connector gateway-cached
  until a fresh call is proven; fixture data never called fresh.

## Dry-run command

```sh
python3 tools/submission_rehearsal.py \
  --expected-build <full-40 main head fetched at run time> \
  --operator-receipt operator.json \
  --receipt submission-rehearsal.json
python3 tools/submission_rehearsal.py --checklist  # runs nothing
```

Gate first: health stamp re-fetched, blocked = zero checks,
exit 3. `--offline` runs packet checks but can never pass.
Unfilled FILL placeholder, stale heads, secret-shaped text, missing
@flydotio/live/repo links, over-length X draft, credential-bearing
URLs, and brain-live dressing while `brain_not_live` blocks all
fail by name. Receipt is a self-reported log, never proof alone.

## Public post drafts (post BEFORE submitting, tag @flydotio)

Drafts only — verify the @flydotio handle on the chosen platform,
attach the 60s demo video if recorded, post only after operator
aggregate pass with `demo_ready: true` at the exact head.

### X

<!-- post:x -->
Meet Devon — she does your day from a Fly Sprite for Hack-mas @flydotio. Messy ask executed, undoable receipt, corrections obeyed, next move surfaced, tools birthed on her disk.
Live: https://devon-canary-camdj.sprites.app
Code: https://github.com/Oluwacutyp/devon-canary
<!-- /post:x -->

### Bluesky

<!-- post:bluesky -->
Devon does your day on a Fly Sprite for Hack-mas @flydotio. Messy ask executed, undoable receipt, corrections obeyed, next move surfaced, tools birthed on her disk. Groq primary, never fallback.
Live: https://devon-canary-camdj.sprites.app
Code: https://github.com/Oluwacutyp/devon-canary
<!-- /post:bluesky -->

### LinkedIn

<!-- post:linkedin -->
For Fly.io Hack-mas @flydotio, we rebuilt Devon around one idea:
Devon does your day.

She lives on a Sprite: today board with your next move from real
state, execution receipts you can undo, corrections that become
standing rules she obeys, proactive wake, and tool-birth — she
generates a missing tool, tests it on the Sprite, writes it into
your scope on disk, and uses it immediately. GitHub work runs
through the Sprites connector with the credential off-Sprite;
guests never see private work. Memory has provenance and
supersession; secret-shaped chat is refused. Honest brain: Groq primary, live only on a validated Groq
receipt, never fallback; no validated receipt yet,
deterministic routing + real tools, named on screen.

Live demo: https://devon-canary-camdj.sprites.app
Code: https://github.com/Oluwacutyp/devon-canary
<!-- /post:linkedin -->

### Reddit

<!-- post:reddit -->
Title: Devon does your day — a personal agent living on a Fly Sprite (Hack-mas)

Body: Built for Hack-mas @flydotio. Devon lives on a Sprite and
does your day: today board + next move, messy asks executed with
undoable receipts, corrections turned into standing rules she
obeys, proactive morning wake, and tool-birth on her own disk
(generate, test, register in your scope, run, data source named
honestly). GitHub via the Sprites connector, credential
off-Sprite. Proof underneath: hash-chained receipts,
judge-sabotage catch + repair, build-stamp gate (landed is not
live, walk refuses stale builds). Brain Groq primary, live only on a validated Groq receipt, never fallback —
deterministic + real tools, labelled.

Live: https://devon-canary-camdj.sprites.app
Code: https://github.com/Oluwacutyp/devon-canary
<!-- /post:reddit -->

## Submission form fields (paste-ready, refresh head/tests first)

Title:
<!-- form:title -->
Devon — she does your day, living on a Sprite
<!-- /form:title -->

Description:
<!-- form:description -->
Devon does your day from a Fly Sprite. One screen: chat, today board, receipt strip, born tools. Give her a messy ask — she plans and executes, receipts it hash-chained, and undo reverses it for real. Correct her ("no — rent is the 3rd, and never comment without asking") and she supersedes the fact and obeys the standing rule on the next ask. She surfaces your next move from real state (manual morning wake until the automation cron is recorded — named, not faked), and when a tool doesn't exist she births it: generates the organ, runs its own test on the Sprite, writes code+test+catalog into your scope on disk, registers it, and executes it immediately with the data source named honestly. GitHub work runs through the Sprites connector, credential never entering the Sprite (fresh-call proof owed while the connector reports gateway-cached — named); guests never see private repos, owner scope needs the owner key. Memory underneath: per-user, provenance, supersession, secret-shaped chat refused. Proof drawer: tamper catch + repair, build-stamp gate — landed is not live and her live-walk refuses stale builds. Honest brain: Groq primary, live only on a validated Groq receipt, never fallback; no validated Groq receipt yet, deterministic routing + real tools, named on screen instead of faked. Python stdlib only, built during Hack-mas.
<!-- /form:description -->

Code:
<!-- form:code -->
https://github.com/Oluwacutyp/devon-canary
<!-- /form:code -->

Live demo:
<!-- form:live -->
https://devon-canary-camdj.sprites.app
<!-- /form:live -->

Public post (required before submitting; fill after posting):
<!-- form:post_url -->
<FILL:post-url-after-posting-tagging-flydotio>
<!-- /form:post_url -->

Video (encouraged, not scored; fill link or write none):
<!-- form:video_url -->
<FILL:video-url-or-none>
<!-- /form:video_url -->

## Hand steps, in order

1. Redeploy exact head; operator one-command aggregate pass with
   `demo_ready: true`. Fix anything red first.
2. Fill every FILL placeholder here and in the packet at that head.
3. Record 60s demo (`?demo=1` fresh guest, owner key off camera).
4. Post publicly tagging @flydotio; save post URL into the form
   field above.
5. Re-run the submission rehearsal; only `rehearsal_pass` proceeds.
6. Submit at https://fly.io/hackmas/ before the deadline with code
   link, demo, short description. Save confirmation.
7. Keep Sprite + connector alive through Jan 7; watch entrant
   email. Entrant/billing are death/Anu hand steps throughout.

Final gate: `docs/ENTRY-READINESS.md` + `tools/entry_readiness.py` (v15-doors-evidence) after operator + submission rehearsal; prep only, never deploys/posts/submits.

Final compiler: `docs/EVIDENCE-BUNDLE.md` + `tools/evidence_bundle.py` (v15-doors-evidence) after entry readiness; compiles operator+submission+entry+brain guest/owner receipts, hand steps named missing never claimed done; prep only, never deploys/posts/submits.

Doors (v15): `docs/DOORS.md` — research named-unavailable until source door granted, money/health local deterministic, reminders fire only on wake; doors waive no gate.
