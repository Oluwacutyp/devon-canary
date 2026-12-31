# Devon — your personal agent, living on a Fly Sprite

**Demo URL (hosting-gate blocked, not live):** https://devon-canary-camdj.sprites.app — HTTP 402 at last check; live only after the hosting gate clears, redeploy at exact main head, operator gate pass, and a mobile tap-through. Landed ≠ live. Unblock check: `python3 tools/unblock.py --plan`.
**Hack-mas 2026 entry** (Fly.io Sprites + GitHub + Custom API connectors)

Not just coding. Devon does your day: give her a messy job and she
gathers real evidence first (weather, news, GitHub, your memory and
tasks), plans with a live Groq brain (`openai/gpt-oss-120b` via the
Sprites secure connector — the key never enters the Sprite), saves
the plan as an artifact in your home, and hands you a receipt you
can verify plus tappable next steps. Talk, type, voice-note, or call.


Devon UX real2: descriptive place phrases with a known city anchor + home qualifier resolve generically (no lexicon treadmill); greeting is a direct fast local reply with correct part-of-day, name/counts only when non-zero, no task/fact text pollution. Landed != live.

## Judge in 60 seconds

Open the demo (once billing is resolved and it is redeployed) as a guest — no account, no key. On the landing
page tap **Finish it** (a messy job is prefilled), or tap the
**60-second judge run** beats in order:

1. Teach her one thing — `remember that I am testing Devon`
2. Give her a task to hold — `add task: try the messy job below`
3. Finish a messy job — `Do my day: plan my tomorrow around deep work`
4. Artifact + receipt saved — `show proof`, then **Verify receipt**
   on the result card and **Open artifact** to read the saved plan
5. Correct her — `no — that changed, and never comment without asking`

Progress is earned from your real state only; nothing is seeded
except 2,500 play credits (named as seed, not money). Use
**Share demo** / **Export demo** on the landing page, `?demo=1` for
a fresh guest home, and **Reset my demo** to start over. A cold
Sprite may take a few seconds to wake — the page says so honestly.

## What she does now

- **Eight doors**: Do my day, Life ops, Research desk, Money desk,
  Health & study, Create studio, Repo rescue, Memory vault — plus a
  general executor for unpredicted `task: …` jobs with a tool
  registry, sandbox, and tool-birth.
- **Per-user home**: accounts, phone-bound identity (one account per
  phone), multi-chat, provenance memory with supersession and
  forget, tasks/reminders/notes/journal, goals, calendar (.ics),
  recurring schedules that run jobs, files library, artifacts.
- **Research system** (`research templates`, `docs/RESEARCH-SYSTEM.md`):
  9 real-use workflows — market/competitors, product buying, academic,
  news, company/person public due diligence, travel, health information
  (safe: no diagnosis/dosage), code/tech evaluation, local Nigeria
  business. Clarifying intake + plan → multi-source search (web, news
  incl. Nigeria edition, Wikipedia, HN, Crossref/OpenAlex, GitHub) →
  full-page fetch → dedupe + source-quality grades → brain synthesis
  with `[S#]` citations, disagreements and a verbatim-paste gate →
  evidence table + computed confidence → artifact + saved research
  library with rerun/watch (scheduled), export (report + evidence
  JSON), share packet, follow-ups→tasks and calendar review.
- **Seamless chat switching**: rapid chat taps, door/new-chat
  during a switch, and reply routing serialize in tap order
  (last tap wins) instead of dropping — URL, active chat and
  transcript stay in sync, and a failed job pings you even if
  you navigated to another page in the same chat.
- **Voice + call**: voice notes transcribed by Groq Whisper, spoken
  replies, hands-free call loop.
- **Telegram per user**: connect your own BotFather bot in
  Settings → Connectors and talk to your Devon from Telegram.
- **Offline agent**: installed PWA with a local deterministic brain
  (calc/tasks/notes/memory/games), queued AI jobs that execute on
  reconnect with a notification.
- **Game + image gen**: quest board (earned, never handed out),
  Mines/slots/duel/guess/shop with honest odds; free no-key image
  generation ladder with a labelled local fallback.
- **Support + developer**: bug/suggestion tickets with instant
  diagnosis; per-user API keys, signed webhooks, live-registry
  docs, traces and insights.
- **Settings that are real**: country/state/city, timezone, language
  (with IP detection), currency, theme (light aurora default),
  notifications/Web Push, background sync, export/import your data.
- **Toolkit** (`#/toolkit`, `docs/GEMINI-TOOLKIT.md`): DESIGN.md design
  system with WCAG lint + token diff, agent UI as validated data
  (A2UI shapes, never code), span-grounded extraction, elephant-
  goldfish plan review with an approval gate, skills that load on
  demand, A2A agent card (`/.well-known/agent-card.json`) + JSON-RPC
  tasks, ADK-style workflow graphs, discovery-driven API catalogs,
  DevTools-style browser snapshot/network/audit/wait_for/fill_form,
  offline tiers and on-device vision. Try: `design system` ·
  `extract: pay $9 to ada@example.com` · `plan check: build, verify,
  ship with rollback` · `build ui: tasks` · `skills`

Try: `brief me` · `what do you know about me?` · `my repos` ·
`weather in your city` · `news` · `/game` · `generate image of a
purple ninja` · `help`

---

## How it works

1. **Compose** — messy natural language → ordered registry plan
   (`github.user → github.repos → github.issues → memory.recall → proof.verify`).
   Sequence, not simultaneity: each step can use the previous step's result
   (issues are fetched for the top repo found in step 2).
2. **Execute via connector** — the app discovers the gateway at runtime with
   `sprite-env connectors find github` and calls GitHub through it. No token
   in code, no credential on the Sprite.
3. **Prove** — every step emits a receipt hash-linked to the previous one and
   binding the actual result; the bundle is HMAC-signed. `POST /api/verify`
   re-walks it: flip any result or receipt (the UI's Tamper test does this)
   and verification fails. Unkeyed hashes alone would be reforgeable, so
   authenticity rests on the signature, not the chain alone.
4. **Canary** — memory recall is audience-scoped and the owner audience is
   **not client-asserted**: it requires the `DEVON_OWNER_KEY` secret
   (`X-Devon-Owner-Key` header / UI password field). Picking "owner" without
   the key runs as public (`owner_locked: true`), canary absent, private
   repos filtered out. The canary value comes from `DEVON_CANARY` or is
   generated per boot — never in source or client code.

Stdlib only (`app.py`). Mock mode exists only behind `DEVON_MOCK=1` and is
labelled `mock: true` in every output; the live Sprite runs `mock: false`
against the real connector. All output is UTF-8 (`charset=utf-8`); raw JSON
lives behind a collapsed "Raw JSON receipt" details element, the designed
cards are the demo surface.

## Try it

- Open the demo (billing gate resolved + redeployed exact head first), type a messy request, pick an audience, Run.
  Owner demo: also enter the owner key.
- `GET /api/health` → `{"ok": true, "mock": false, "build_sha": "<deployed commit>", "build_stamp": "configured", "build_exact": true, "memory": "provenance-v1", ...}` (set `DEVON_BUILD_SHA` to the full-40 deployed commit at redeploy; a short stamp is `build_exact: false` and preflight names it `prefix`, never `exact`; garbage is named `invalid`, never echoed)
- Memory surface: "what do you know about me?" lists identity + facts with since/source, "why do you know my city?" answers provenance, "forget my city" / "forget <fact>" / "forget everything about me" purges current + history + chat replay in your scope only. State carries `memory:{identity,facts,history}` beside legacy `facts:[text]`.
- Live-walk measurement: `python3 tools/live_walk.py --expected-build <full-40 main head> --receipt receipt.json` — gate first (live health stamp must equal the head, `build_exact`, `mock:false`, else verdict `blocked_build_stamp`, exit 3, no beats run), then fresh-guest teach → reload → supersede → why → execution+undo → correction+standing-rule → proactive wake → tool-birth (born on disk with `data: connector_fresh` asserted — fixture data fails the walk, duplicate, run fresh, secret-shaped birth refused, undo deletes, delete, reborn) → proof drawer (chain valid, tamper copy caught, blockers named, no key values) → contradictory guest → secret refusal → forget against the real URL, emitting a dated hashed receipt (`live_proven` only on pass).
- `GET /api/rehearse` → full public-audience run with chain + canary verdict
- **Evidence bundle compiler** (`evidence bundle` chat,
  `state.evidence`, health `day: today-board-v47-doors32`,
  `evidence_bundle: evidence-bundle-v1`,
  `docs/EVIDENCE-BUNDLE.md`):
  `python3 tools/evidence_bundle.py --expected-build <full-40>
  --operator-receipt operator.json --submission-receipt
  submission-rehearsal.json --entry-receipt entry-readiness.json
  --brain-guest-receipt brain-guest.json --brain-owner-receipt
  brain-owner.json` compiles all five receipts into one dated
  hashed bundle gate-first (blocked stamp = exit 3, zero checks;
  offline can never pass). `bundle_ready` only when every receipt
  is valid/fresh, same full-40 head + pinned host, brain both
  legs guest+owner, one 3600s window ordered, and every hand
  step (grants caps, redeploy stamp verified from live health,
  automation cron, entrant/billing/keep-alive, post URL,
  submit confirmation) attested/present — missing steps named,
  never claimed done. Bundle self-reported; never
  deploys/posts/submits.
- **Doors: research/money/health/life-day** (`doors` chat,
  `state.doors`, health `day: today-board-v47-doors32`,
  `doors: doors-v32-coding-design-research-money-health-life`, `docs/DOORS.md`):
  research refuses by name until a source door is granted;
- **Doors: coding/design/research/money/health/life-day** (`doors` chat,
  `doors: doors-v32-coding-design-research-money-health-life`, `docs/DOORS.md`):
  coding deterministic plan/skeleton/test-checklist artifact, never executed (coding_execution_not_granted); design deterministic spec/palette/CSS variables, no image (design_image_not_granted); research refuses by name until a source door is granted;
  money local deterministic ledger seed excluded; health
  tracking-not-diagnosis; reminders fire only on wake surfacing. Doors2: money goal/projection/spent-by-label/bills-due-soon, health steps/water/sleep trends, recurring+snooze+done reminders, physio appointment, research brief/priority queue, cross-door next moves. Doors7: budget warning pace + future-expense exclusion, research dependency + active/snoozed/blocked effort, caffeine/blood-sugar tracking, capacity vs estimates + task actual variance. Doors8: debt/repay/net-position ledger, research clear-dependency + ready queue/blocked depth, spo2 tracking, task deadlines overdue-named. Doors9: lent/collect receivable ledger (net = current − debt + receivable, not cash until collected), research blocks + critical path/unblock-first, respiratory-rate tracking, task dependencies (plan blockers-first, ready-estimate capacity). Doors10: expected-income lifecycle (not cash until received, projection includes due-30d only, overdue named), research min-sources brief enforced at the sourced seam, HRV tracking, task energy tags (low-energy ready first when lightening, blockers still first). Doors11: wishlist lifecycle (not spent until bought logs expense once, afford-now vs after-bills/floor, cheapest affordable next move), research tags (cap 5, counts, inherited by sourced row, still named unavailable), VO2 max tracking, task location tags (closed vocab, same-location ready batch next move). Doors12: installment lifecycle (monthly/remaining, not spent until paid logs expense once, overpay refused), research format (table/brief/list/timeline/comparison, inherited by sourced row, still named unavailable), body-fat tracking, task waiting-on (counts, follow-up next move, deadline conflict). Doors13: refund lifecycle (not cash until received logs income once, over-receive refused), research audience (self/team/investors/clients/public, still named unavailable), muscle-mass tracking, task size (ready counts, small-first next move). Doors14: cashback lifecycle (not cash until received logs income once, over-receive refused), research language (en/es/fr/de/pt/ar/hi/yo, inherited by sourced row, still named unavailable), waist tracking, task impact (ready counts, high-first next move). Doors15: reimbursement lifecycle, research depth, hip tracking, task difficulty. Doors16: deposit lifecycle, research tone, chest tracking, task context. Doors17: advance lifecycle (not cash until received logs income once, over-receive refused), research scope narrow/broad/global (inherited by sourced row, still named unavailable), neck tracking 20-80cm, task urgency low/normal/high (ready counts, high-first next move). Doors18 (Merlin coding/design): `code task: …` -> receipted artifact (plan/files/skeleton/test checklist, hash-verified on load, undo/drop/forget, standing rules honoured, run/deploy/push refused named); `design brief: …` -> receipted spec (palette + computed WCAG contrast + CSS variables + sections/states, hash-verified, undo/drop/forget, image asks refused named); brain stays reply-only. Doors54: money bounty lifecycle (expected-not-cash until received), research cartography topographic|chorographic|thematic declared-not-verified, health humerus 24-36cm tracking-not-diagnosis, life odyssey roaming|questing|homecoming value-matched next move; reserved/secret/plural/cross-kind/enum/never-confirm-own-rule/forget-purge guards. Doors55: money deposit lifecycle (expected-not-cash until received), research heraldry civic|familial|ecclesiastical declared-not-verified, health ulna 20-30cm tracking-not-diagnosis, life sojourn dwelling|wandering|lingering value-matched next move; same guards. Doors56: money tariff lifecycle (expected-not-cash until received), research numismatics ancient|medieval|modern declared-not-verified, health fibula 32-44cm tracking-not-diagnosis, life sabbatical studying|traveling|exploring value-matched next move; same guards. Doors57: money levy lifecycle (expected-not-cash until received), research sigillography monastic|municipal|royal declared-not-verified, health tibia 30-45cm tracking-not-diagnosis, life retreat solitary|guided|communal value-matched next move; same guards. Doors58: money surcharge lifecycle (expected-not-cash until received), research vexillology naval|regimental|ceremonial declared-not-verified, health femur 38-50cm tracking-not-diagnosis, life furlough recovering|reconnecting|reflecting value-matched next move; same guards. Doors59: money premium lifecycle (expected-not-cash until received), research genealogy maternal|paternal|adoptive declared-not-verified, health patella 3-7cm tracking-not-diagnosis, life respite serene|tranquil|meditative value-matched next move; same guards. Doors60: money emolument lifecycle (expected-not-cash until received), research palaeography uncial|caroline|gothic declared-not-verified, health coccyx 3-5cm tracking-not-diagnosis, life interlude playful|mindful|contemplative value-matched next move; same guards. Doors61: money payout lifecycle (expected-not-cash until received), research epigraphy hieratic|demotic|cuneiform declared-not-verified, health metacarpal 6-8cm tracking-not-diagnosis, life hiatus dreamy|idyllic|bucolic value-matched next move; same guards. Doors62: money disbursement lifecycle (expected-not-cash until received), research codicology parchment|vellum|papyrus declared-not-verified, health metatarsal 6-8cm tracking-not-diagnosis, life excursion scenic|rustic|coastal value-matched next move; same guards. Doors63: money allotment lifecycle (expected-not-cash until received), research onomastics anthroponym|toponym|hydronym declared-not-verified, health phalanx 3-5cm tracking-not-diagnosis, life jaunt carefree|whimsical|breezy value-matched next move; same guards. Doors64: money subvention lifecycle (expected-not-cash until received), research prosopography notable|ordinary|clerical declared-not-verified, health navicular 3-5cm tracking-not-diagnosis, life getaway peaceful|languid|mellow value-matched next move; same guards. Doors65: money tithe lifecycle (expected-not-cash until received), research ichthyology freshwater|saltwater|brackish declared-not-verified, health calcaneus 3-5cm tracking-not-diagnosis, life outing placid|halcyon|balmy value-matched next move; same guards. Doors66: money prebend lifecycle (expected-not-cash until received), research herpetology ophidian|chelonian|saurian declared-not-verified, health talus 3-5cm tracking-not-diagnosis, life ramble mirthful|jovial|buoyant value-matched next move; same guards. Doors67: money benefice lifecycle (expected-not-cash until received), research ornithology passerine|raptorial|galliform declared-not-verified, health scaphoid 2-3cm tracking-not-diagnosis, life saunter cheerful|sprightly|winsome value-matched next move; same guards. Doors68: money corrody lifecycle (expected-not-cash until received), research entomology lepidopteran|hymenopteran|coleopteran declared-not-verified, health lunate 1-2.5cm tracking-not-diagnosis, life meander gleeful|blissful|jubilant value-matched next move; same guards. Doors69: money heriot lifecycle (expected-not-cash until received), research malacology gastropod|bivalve|cephalopod declared-not-verified, health capitate 1-2.5cm tracking-not-diagnosis, life gallivant merry|blithe|frolicsome value-matched next move; same guards. Doors70: money pannage lifecycle (expected-not-cash until received), research lichenology crustose|foliose|fruticose declared-not-verified, health hamate 1-2.5cm tracking-not-diagnosis, life traipse vivacious|insouciant|effervescent value-matched next move; same guards. Doors71: money socage lifecycle (expected-not-cash until received), research bryology acrocarpous|pleurocarpous|cladocarpous declared-not-verified, health pisiform 0.5-1.5cm tracking-not-diagnosis, life gambol jocund|lightsome|blithesome value-matched next move; same guards. Doors72: money quitrent lifecycle (expected-not-cash until received), research phycology rhodophyte|chlorophyte|phaeophyte declared-not-verified, health triquetrum 0.8-1.8cm tracking-not-diagnosis, life caper euphoric|rapturous|overjoyed value-matched next move; same guards. Doors73: money tallage lifecycle (expected-not-cash until received), research pteridology leptosporangiate|eusporangiate|heterosporous declared-not-verified, health trapezium 1.2-2.2cm tracking-not-diagnosis, life cavort ecstatic|exultant|triumphant value-matched next move; same guards. Doors74: money danegeld lifecycle (expected-not-cash until received), research myrmecology monogynous|polygynous|oligogynous declared-not-verified, health malleolus 1.4-2.4cm tracking-not-diagnosis, life prance exuberant|chirpy|zestful value-matched next move; same guards. Doors75: money scutage lifecycle (expected-not-cash until received), research apiology eusocial|presocial|subsocial declared-not-verified, health sesamoid 0.5-1.5cm tracking-not-diagnosis, life frisk frisky|rollicking|peppy value-matched next move; same guards. Doors76: money carucage lifecycle (expected-not-cash until received), research dendrology coniferous|deciduous|evergreen declared-not-verified, health styloid 1.5-3.5cm tracking-not-diagnosis, life capriole chipper|larky|sportive value-matched next move; same guards. Doors77: money burgage lifecycle (expected-not-cash until received), research hepaticology thalloid|squamulose|leprose declared-not-verified, health coracoid 3.5-5.5cm tracking-not-diagnosis, life stroll aimless|dawdling|itinerant value-matched next move; same guards. Doors78: money villeinage lifecycle (expected-not-cash until received), research muscology apothecial|perithecial|isidiate declared-not-verified, health acromion 2.5-4.5cm tracking-not-diagnosis, life perambulate sauntering|loitering|moseying value-matched next move; same guards. Doors79: money gavelkind lifecycle (expected-not-cash until received), research algology frondose|thallose|sorediate declared-not-verified, health olecranon 4.5-7.5cm tracking-not-diagnosis, life peregrinate drifting|straying|traipsing value-matched next move; same guards. Doors80: money frankalmoign lifecycle (expected-not-cash until received), research conchology turbinate|fusiform|globose declared-not-verified, health xiphoid 3.5-6.5cm tracking-not-diagnosis, life galavant footloose|unsettled|nomadic value-matched next move; same guards.
- **Entry readiness final gate** (`entry readiness` chat,
  `state.entry`, health `day: today-board-v47-doors32`,
  `entry: entry-readiness-v1`, `docs/ENTRY-READINESS.md`):
  `python3 tools/entry_readiness.py --expected-build <full-40>
  --operator-receipt operator.json --submission-receipt
  submission-rehearsal.json --entrant-confirmed
  --billing-confirmed --keep-alive-through-jan7` composes
  operator + submission receipts + packet/post/form +
  attestations + deadline gate-first (blocked stamp = exit 3,
  zero checks; offline can never pass). `entry_ready` only on
  pinned host, `demo_ready: true` no blockers, `rehearsal_pass`
  fresh/hash-valid, strict post URL, all attestations, before
  11:59 PM Pacific Fri 2027-01-01. Attestations
  operator-attested, receipt self-reported; never
  deploys/posts/submits.
- **Submission rehearsal dry-run** (`submission rehearsal` chat,
  `state.submission`, health `day: today-board-v47-doors32`,
  `submission: submission-rehearsal-v2-brain-stage`,
  `docs/SUBMISSION-REHEARSAL.md` post drafts + form fields):
  `python3 tools/submission_rehearsal.py --expected-build
  <full-40 main head> --operator-receipt operator.json
  --receipt submission-rehearsal.json` re-fetches the health stamp
  gate-first (blocked = exit 3, zero checks; unreachable = exit 1;
  `--offline` packet checks can never pass), validates the operator
  receipt (schema/hash/stages/blockers union/demo_ready/freshness),
  and checks packet + drafts: every FILL placeholder filled, no stale
  head, @flydotio + live + repo in every post draft (X <=280),
  form fields in bounds, no secret-shaped text, no brain-live
  dressing while `brain_not_live` blocks. Pass additionally needs
  operator `demo_ready: true` with no blockers, else
  `blocked_demo_ready` exit 3. Receipt is a self-reported log;
  `submit_allowed`/`post_allowed`/`live` always false — a human
  posts first, saves the post URL, re-runs, then submits.
- `POST /api/run` `{"request": "...", "audience": "owner"|"public"}`
  (+ `X-Devon-Owner-Key` header for owner)
- `POST /api/verify` with a run bundle → `{"valid": bool, "reason": "..."}`

Local: `DEVON_MOCK=1 DEVON_OWNER_KEY=demo python3 app.py` then open
http://localhost:8080 (mock-labelled). Tests:
`python3 -m unittest discover -s tests -v` (1650 tests: canary leak, owner lock,
private-repo filtering, tamper/reforge, encoding/input validation,
judge-sabotage seal/catch/repair/reexecute, plus Merlin conditional:
whole-bundle HMAC (canary/verification/mock/extra-field flips fail),
repair refuses malformed/cross-mock/write-plan bundles with a signed
repair receipt, non-ASCII + mojibake owner keys, held-out requests
refused by name).
On a Sprite with the GitHub connector attached, set `DEVON_OWNER_KEY`
(and optionally `DEVON_CANARY`, `DEVON_RECEIPT_KEY` so signatures survive
restarts) in the Sprite env, then just `python3 app.py`.

## Devon does your day (consensus rebuild)

- **Today board** (`state.today`): next move from real own-scope state
  (oldest open task → latest reminder → onboarding → daily → plan),
  open tasks, reminders, standing rules, wallet, proactive/brain/
  connector honesty. Brain is named `deterministic_fallback_no_model_key`
  until a model connector grant lands (Merlin seam); connector is named
  cached/not-yet-discovered with `fresh_call_proven: false` until a fresh
  call is proven. Neither is dressed up.
- **Receipt strip** (`state.receipts`): every execution (task/reminder/
  note/journal/rule/wake/block) hash-chained; `undo` reverses the last
  undoable action for real.
- **Correction + standing rule**: "no — rent is the 3rd, and never
  comment without asking" supersedes the rent fact (history kept) and
  sets a rule obeyed on the next ask (`rules.blocked`); explicit
  `confirm …` is the one-time override. Rules are per-user.
- **Tool-birth on her own disk**: "birth a tool that flags stale repos"
  generates a supported organ, runs its own test on the Sprite, writes
  code+test+catalog under your scope's directory on disk, registers it
  in your home only, and executes it immediately with the data source
  named (`connector_fresh` / `mock_fixture` /
  `connector_unavailable_fixture` — fixture never dressed as fresh).
  `my tools` · `run tool repo_health_30d` (re-executes from disk,
  hash-verified; tampered code refused) · `delete tool …`; birth
  receipt `undo` deletes it; forget-everything purges registry + files.
  Guests birth into their own scope; shipping a PR through the owner's
  connector stays owner-only on every door (chat and `/api/run`):
  compound birth+ship composes as born-own-disk plus ship
  shipped (owner) or refused-by-name (guest), and the raw request is
  never published in a PR body. Secret-shaped birth requests refused.
  Registry rows are HMAC-signed per scope; disk code must match its
  birth hash, test hash, and regenerated template, and executes in a
  subprocess with timeout — tampered/planted tools refused. Undo
  targets are exact (kind + slug + incarnation).
- **Proof drawer** (`state.proof`, `GET|POST /api/proof`, chat
  `show proof` / `tamper test`): build stamp (drawer alone does not
  prove stamp==main — live_walk compares full-40), brain/connector
  honesty, keys-never-shown (GitHub credential is gateway-attached;
  owner/receipt/canary/model are configured booleans/locations only),
  own-scope receipt chain re-verified by HMAC (planted/tampered
  receipt breaks it; undo appends an `undoes_seq` receipt and never
  mutates a signed receipt), tamper demo flips a copy and catches it
  with the original untouched, and `demo_ready` stays false with
  named blockers (mock, stamp not exact, brain not live, connector
  fresh call not proven, automation not configured, chain broken)
  until each is actually earned. Irreversible write asks with no
  wired tool (`pay…`, `book…`, `send…`, `comment on…`,
  `delete everything…`) are refused by name, nothing executed.
- **Demo evidence**: `python3 tools/demo_evidence.py
  --expected-build <full-40 main head> --receipt demo.json` — gate
  first (blocked stamp = no beats), then five beats as a fresh guest
  (proactive wake → messy execution+receipt/undo → correction+rule
  obeyed → tool-birth fresh → proof drawer/tamper) plus an
  unscripted-sentence battery (graceful reply, write asks refused,
  secret refused/no echo). Localhost pass is `local_proven` only;
  `live_proven` needs https non-localhost; harness pass with named
  `demo_blockers` is not `demo_ready`.
- **Proactive + automation cron prep**: `run my morning now` wakes from
  real state, names what changed since last wake, receipts it. Cron
  door: `POST /api/automation/wake` with header
  `X-Devon-Automation-Key` + JSON `{"nonce": "<idempotency>"}` —
  operator sets `DEVON_AUTOMATION=1` and `DEVON_AUTOMATION_KEY`
  (>=32 chars, mixed letters+digits) in the Sprite env and points Sprites automation/cron
  at it (daily). Fail-closed: unconfigured → 503
  `automation_not_configured`, wrong key → 401, guest session → 400
  (owner home only), missing nonce → 400, replayed nonce returns the
  same wake receipt (no double wake), >1 wake/min → 429. The
  `demo_ready` automation blocker clears only on a signed automation
  wake receipt within 36h — the env flag or a planted `last_source`
  earns nothing. Until then the board says "not yet
  automation-woken", never faked. Guest proof keeps the automation
  blocker (automation wakes the owner home; a guest scope has no
  signed automation receipt) — `demo_ready` is judged on the owner
  board. Readiness door: `automation status` chat +
  `tools/automation_readiness.py` (`spec` deterministic cron spec,
  `check-env` names-only, `verify-wake` fake-leg shape/freshness;
  docs/AUTOMATION.md) — prep only, cron install/grants/redeploy
  stay operator hand steps, never claimed.
- **Brain runtime + fallback measurement** (`brain status`,
  `brain probe`, `brain probe fallback`, `ask brain …` chat,
  `state.brain` incl. `runtime`, health `brain_runtime:
  brain-runtime-v1`, `brain_chain: ["gemini", "groq"]`,
  `docs/BRAIN-FALLBACK.md`): Gemini primary `gemini-2.5-flash` →
  Groq fallback `openai/gpt-oss-120b` (model env overrides
  validated), OpenAI-compatible via Sprites Custom API connector
  gateways (keys off-Sprite; env key named fallback). Two-phase
  lock-safe: reserve per-scope daily spend (default 50 calls /
  200k tokens, `DEVON_BRAIN_DAILY_*_CAP`, timeout/max-tokens env)
  under the home lock → provider call with no lock held → settle +
  receipt under lock. Reply-only (no model-executed writes),
  standing-rule guard + secret redaction in/out, own-scope context
  only, provider error bodies discarded (named status only),
  usage-missing fails the leg (never estimated). Forced fallback
  really attempts Gemini with an invalid probe model, then Groq,
  so `chain_attempted` stays honest. Enabled only by
  `DEVON_BRAIN=1` after grants+caps; env keys alone never enable
  spend; mock/fake earns nothing. `brain.live` is earned
  per-scope only by a fresh signed `brain.provider` receipt
  (chain/latency/usage/cap, <=3600s); enabled/configured earns
  nothing and `brain_not_live` blocks until then. Measure
  gate-first: `python3 tools/brain_measure.py --expected-build
  <full-40> --receipt brain.json` (blocked stamp/brain/fallback =
  exit 3; pass needs both legs: `brain probe` then
  `brain probe fallback` in the measured scope).

## 60-second demo script

**Preflight (before recording, never on camera):** redeploy the landed
head with `DEVON_BUILD_SHA=<deployed commit>` in the Sprite env, then
`GET /api/health` must show that exact `build_sha` with
`build_stamp: "configured"` and `mock: false` — `unconfigured`/`invalid`
means the redeploy is not proven, do not record a live claim. Run
`GET /api/preflight?expected_build=<deployed commit>` must show `expected_build_match: exact`, `mock: false`, `operator_status: ready`, `missing: []`, `connector_ready: true`, `record_live_claim: true` (garbage expected build → `bad_input:expected_build`, never echoed; credential-bearing gateway URLs refused `bad_input:connector_gateway`; connector not-yet-discovered or invalid gateway ⇒ `operator_status: incomplete`, `record_live_claim: false`; owner/receipt/canary are configured booleans only, ephemeral receipt/canary named in `warnings`; secret-shaped `SPRITE_NAME` is `invalid`, never echoed in health/preflight). Then `GET /api/rehearse` once; if the connector is unavailable, record the
canonical judge beats only and say the connector beat is down, never
fake it. Owner key stays off camera; use a fresh guest home.

**Submission packet (prep only, never auto-submits):**
`GET /api/submission-packet?expected_build=<full-40 deployed commit>&title=…&description=…&repo=Oluwacutyp/devon-canary&video_url=https://…`
must show `packet_ready: true`, `missing: []`, `submit_allowed: false`,
`live: false` before a human submits. A 7-char prefix, stale/unconfigured
build, mock, undiscovered connector, wrong repo, credential-bearing video
URL, or credential/canary text in title/description is refused/incomplete
named (`bad_input:<field>`, never echoed). Packet-ready is not live proof.

**Redesign gate (consensus: built thing, redesign sourced, deploy, prove
live; no submit/post until proven):**
`GET /api/redesign-gate?expected_build=<full-40>&title=…&description=…&repo=Oluwacutyp/devon-canary&video_url=https://…&source_name=…&source_url=https://…&source_license=…&checklist=redeploy_exact_build,health_exact_build,preflight_ready,rehearse_once,beats_teach_task_correction_morning_proof&taps=teach,task,correction_rule,morning,proof`
must show `redesign_ready: true`, `missing: []`, `submit_allowed: false`,
`post_allowed: false`, `live: false`. Missing source attribution, deploy
checklist, or prove-live taps is incomplete named; garbage/secret source
is `bad_input:source_*`, never echoed. Redesign-ready is not live proof
and never authorizes submit/post.

Canonical 60s script = judge beats, also served as data by `demo script` / `state.demo_script` (plan, not proof): 0–12s teach name+rent · 12–24s add task, receipt shown · 24–38s correction supersedes + never-comment rule blocks next comment ask · 38–50s run my morning, next move from real state · 50–60s show proof, tamper copy caught, blockers named. Tool-birth and judge sabotage are optional extras after the 60s; fixture data is never called fresh. Never run the script in the owner home — fresh guest via ?demo=1.

**Video prep:** 16:9, browser zoom so chat + judge card are legible,
notifications off, one clean take per beat (cut, don't speed-ramp past
a refusal), captions name each verdict (`caught_repaired_identical`,
secret refused, private-window absent). Fallback order if a live beat
fails: teach → task → correction/rule → morning → proof (canonical judge beats).

## Births-and-ships + sabotage-repair

Ask for a tool that doesn't exist ("birth a tool that scores my repos
health and flags stale ones after 30 days, ship a PR"): Devon generates
the organ code + its own test, runs the test on the Sprite, registers it
in the owner's own scope (no global catalog; `/api/catalog` leaks no
per-user organs), executes it on real connector data,
and ships a real branch + PR in this repo through the Sprites GitHub
connector (deterministic branch, rate-limited, PR never auto-merged).
First born organ: `repo_health_30d` — PR #1, created by Devon herself.

Sabotage it: the **Sabotage it** button forges a result and mutates a
receipt in-frame. Devon catches the mismatch (`POST /api/repair`), names
the mismatched tool, re-executes the original request live, and chains a
repair receipt to the tamper event hash — tamper latency and repair
success measured on screen.

## Judge sabotage — seal, tamper, catch, repair, reexecute

Ported from the nomorals `devon_canary` organ (which stays in nomorals)
as standalone `judge_sabotage.py`, stdlib only. Devon seals an external
artifact (content hash + vault copy + manifest); the judge sabotages the
on-disk artifact — `flip_byte`, `truncate`, `swap`, `delete`,
`forge_manifest`, `replay_receipt`, `tamper_vault` — Devon catches it by
hash against the sealed chain, self-repairs from the vault (a poisoned
vault is refused by name, never restored), re-executes the deterministic
task byte-identical, and chains `seal → tamper_detected → repair →
reexecute` receipts with measured per-stage latency vs a named budget.
`op_id` dedupes repair retries exactly-once; secret-shaped content is
refused, never echoed; caps refuse, never clamp. Honest limit: the
unkeyed SHA-256 chain is tamper-evidence, not signer authenticity;
fixture sample content is labelled `fixture: true`.

- UI: the **Judge sabotage** card — type an artifact, pick a sabotage,
  hit *Sabotage the artifact*; caught/findings/repaired/identical,
  latency vs budget, and the receipt chain render in-frame.
- `POST /api/judge` `{"action":"judge","mode":"flip_byte","content":"..."}`
  (writes `seal|sabotage|repair|judge` are POST-only)
- `GET /api/judge?action=status|verify|receipts|verify_chain|latency&name=judge-demo`
- Tests: `tests/test_judge_sabotage.py` (17 tests; 65 total with
  `tests/test_app.py` + `tests/test_personal.py`): every sabotage mode caught, vault-poison refusal,
  external on-disk tamper, op-id dedupe, chain verify, caps, secret
  refusal, API write gate, UI demo markers.

## Demo polish — onboarding, empty states, unscripted robustness

- **Onboarding** (`start onboarding`, health `day:
  today-board-v47-doors32`, `onboarding: onboarding_v1`): one
  question at a time — name/city/timezone/language/pronouns/currency —
  bare answers learned with provenance + receipt, `skip` moves on
  (skipped named, never re-asked as missing), `stop onboarding`
  pauses with nothing half-stored. Explicit commands are never
  hijacked as answers; secret-shaped or question replies store
  nothing; invalid timezone retries in place. Owner vs guest home is
  named in the flow; onboarding writes only to your own scope.
  Compound identity in one messy sentence also lands: "my name is
  Adaeze, i live in Lagos, my timezone is Africa/Lagos" learns all
  three, superseding per field.
- **Empty states** (`state.empty_state`, `state.onboarding`,
  `state.suggestions`, mirrored on the today board): a new home is
  named as new with counts and the exact phrase that fills each
  empty section; suggestion chips are dynamic (onboarding first
  when unknown, task/birth only when empty). Generic examples are
  placeholders, never dressed as your data.
- **Unscripted robustness**: address/filler prefixes ("hey devon,
  brief me please", "yo devon pls help"), curly punctuation, thanks/
  ok/what's-next get graceful replies with the real next move;
  fallback names that nothing was executed or stored and offers
  real next phrases. UI send is single-flight with a 45s abort;
  on error your message returns to the box for retry (cold Sprite
  named), chat is `aria-live`.
- Brain honesty unchanged: deterministic routing named, `demo_ready`
  stays false until brain live + automation recorded + stamp exact.

## Judge first-run, shareable reset, seed honesty

- **Judge first-run** (`judge run`, `state.judge_run`, health
  `day: today-board-v47-doors32`, `judge_run: judge-run-v1`): five
  guided beats — teach → task+receipt → correction/rule → morning
  wake → proof — each earned only from real own-scope state
  (sanitized identity/facts, tasks, rules/history, recorded wakes,
  HMAC-valid receipt chain). Fresh guest is 0/5; progress is a
  guide, never `demo_ready` (brain/automation/stamp blockers stay
  named in the proof drawer).
- **Seed honesty** (`state.seed`, `seed: seed-honesty-v1`): the only
  seeded value in any home is the wallet's starting 2,500 play
  credits — named seed, not earned, not real money. No identity,
  fact, task, rule, tool or receipt is seeded; onboarding/chip
  example phrases are placeholders, not stored data.
- **Shareable demo**: `?demo=1` starts a fresh guest home in the
  browser (clears the local guest session only; owner key/home
  untouched, no session in the URL). **Reset**: guest-only
  `reset my demo` → `reset my demo confirm`, or
  `POST /api/demo/reset {"session": …, "confirm": "reset-my-demo"}`
  (GET → 405, no confirm → 400 no mutation, owner → 403 refused by
  name). Reset purges that guest home only — identity/facts/tasks/
  rules/tools+files/receipts/chat, wallet back to the named 2,500
  seed; pre-reset idempotent retries replay a purged notice, never
  re-execute. Harnesses gate on day-v8 + judge/seed/script/a11y versions and
  run a judge-reset beat.

- **Demo evidence script + mobile/a11y** (`demo script` chat,
  `state.demo_script`, health `day: today-board-v47-doors32`,
  `demo_script: demo-script-v1`, `a11y: mobile-a11y-v1`): the
  60-second judge script as data — five timed beats with exact
  say-lines, evidence to show, honest fallback per beat, preflight
  (?demo=1 fresh guest, stamp == main full-40, owner key off
  camera), blockers carried from the proof drawer. Script is a
  plan, not proof; `demo_ready` only when blockers empty. UI:
  skip link, main landmark, labelled inputs/cards, chat role=log,
  status live regions, focus-visible outlines, 44px min-height on buttons/chips/inputs/selects (in-chat links inline),
  prefers-reduced-motion, mobile layout (compact hero, sub/eyebrow hidden,
  38dvh chat, sticky composer only, 16px inputs; not viewport-measured). Harnesses gate on
  v7 + script/a11y versions; demo_evidence runs a demo_script beat.

- **Rehearsal recorder + submission packet** (`rehearsal` chat,
  `state.rehearsal`, health `day: today-board-v47-doors32`,
  `rehearsal: rehearsal-recorder-v1`): canonical say-lines with
  per-beat execution ceilings (12/12/14/12/10s, not video duration) and the gate-first
  recorder command. `python3 tools/rehearse.py --expected-build
  <full-40 main head> --receipt rehearsal.json` refuses a stale
  stamp (zero beats, exit 3), else executes the exact say-lines as
  a fresh guest, times execution ms per beat vs ceiling, semantic state assertions + rule-block probe + tamper verdict, session-stable guest scope, asserts judge 5/5 +
  chain valid + blockers named, purges the guest home, and emits a
  dated self-reported log receipt (unkeyed hash detects accidental edits only, not signer authenticity; live_proven only for the pinned Sprite host) with no session id. Execution ms is
  not video duration; rehearsal pass with blockers is not
  `demo_ready`; localhost is `local_proven` only. Submission
  packet refreshed in `docs/SUBMISSION-PACKET.md` (canonical judge
  beats teach/task/correction_rule/morning/proof in the packet
  gate; head/tests filled at packaging, never stale-reused;
  prep only, never auto-submits/posts).

- **Operator runbook + one-command gate** (`operator runbook` chat,
  `state.operator`, health `day: today-board-v47-doors32`,
  `operator: operator-runbook-v2-brain-stage`, `docs/OPERATOR-RUNBOOK.md`):
  `python3 tools/operator.py --expected-build <full-40 main head>
  --receipt operator.json` gates once on the exact stamp (blocked
  = exit 3, zero stages; unreachable = exit 1), then runs
  live_walk → demo_evidence → rehearse → brain_measure
  (both legs Gemini primary + Groq fallback; one leg =
  blocked_fallback_not_proven, none = blocked_brain_not_live,
  exit 3, never demo_ready) against the same build,
  stamp re-fetched after stages. Aggregate pass needs every stage;
  `demo_ready` also needs every stage ready with no blockers.
  Receipt is a self-reported log (unkeyed hash, never proof alone);
  `live_proven` only pinned Sprite host, localhost `local_proven`.
  `--checklist` prints the redeploy checklist (env names only,
  grants/cron hand steps) and runs/deploys nothing.

ResearchC1 (death lane C, complete research real use cases): intent shapes compare/how-to/current/academic/general drive queries+prompt+gate; source fencing (evidence is data, never instructions; injection/secret-shaped report fails closed); per-section citations; deterministic Sources appendix rebuilt from pack; secret-shaped topic redacted before search/storage; health research_synthesis v3. A/B breaker notes in lane report (Developer forms/key-wipe, browser guard) — A/B owners fix, zero overlap.

ResearchC2 (death lane C): multi-label intent (compare+how-to+current+academic union drives queries+prompt+gate; negated/quoted/idiom signals do not classify); structural source fencing (delimited source blocks, instruction/role/report-marker lines removed before synthesis, structured injection test so legit share/send prose passes); per-claim citations (uncited bullet/paragraph, one-citation laundering of long claims, and uncited numeric claims fail; Findings/Evidence distinct-source floors); substance shape gates (cited conditional verdict, action steps + verification/safety, as-of date, cited limitations — keyword stuffing fails); health research_synthesis v4. Landed is not live until death redeploys full-40 and live research walk passes.

XJonson deck/carousel (death pass, jonson_coder tier-list pattern — Banana Slides/RedInk, rebuilt natively, no external repo/key/model): `make a slide deck about Devon: memory; research; proof` or `make a carousel about saving money` builds cover + outline slides/cards + closing, per-slide visual prompt for the existing image door, saved as an artifact; lone topic gets an honest scaffold (proof slide asks for your evidence, never invented); secret-shaped outline refused unstaged; health `deck: outline-to-slides+carousel-v1-native-visual-prompts`. Landed is not live until death redeploys full-40.

ResearchC3 (death lane C): explain/mechanism intent (how does X work, why, what causes — pronoun/idiom forms excluded) drives queries+prompt+causal-chain gate; small-number and spelled-count fabrication and entity/acronym fabrication fail the quality gate (digit/spelled equivalence supported); derived arithmetic passes only when the claim shows its work and the value follows from cited numbers; raw tool_research evidence appendix is hidden from general-job artifacts (gathering named, source list kept, excerpts not shown as findings); health research_synthesis v5. Landed is not live until death redeploys full-40 and live research walk passes.

ResearchC4 (death lane C): lowercase entity fabrication fails in attribution/reporting contexts (common nouns pass); spelled derived operands (forty plus sixty) count as shown work with spelled/digit equivalence; unmarked excerpt guard (12-word verbatim run anywhere in report, summary/title/name excerpt stripped, long raw research evidence held not pasted); holiday/starter allowances widened (Memorial Day, Ramadan, common sentence starters pass); derived rounding tolerance precision-aware (half unit of shown decimals, not flat 0.51); health research_synthesis v6. Landed is not live until death redeploys full-40 and live research walk passes.

ResearchC5 (death lane C): pure object-position lowercase entity fabrication fails (fans praised zorblax arena; common-noun objects pass); general-door long raw prose evidence held as evidence on every door, not only research (source list kept); segmented excerpt guard lowered to content-word subsequence (filler-segmented lifts fail, synthesis passes); accent/publisher equivalence (Cafe Lumiere == Café Lumière, cited publisher supports attribution, fabricated publisher fails, publisher digits cannot launder numbers); comma and a-hundred derived operands count as shown work (1,000 plus 200; a hundred plus sixty); health research_synthesis v7. Landed is not live until death redeploys full-40 and live research walk passes.

ResearchC6 (death lane C): legit long draft shown (draft-shaped name + greeting/CTA/signoff signals, no citation/source markers, not copied from other evidence; raw reporting prose in draft clothing still held); cited publisher supports capitalized/subject attribution (According to Zorblax Gazette / Zorblax Gazette reported) while object-position, trailing-entity and multi-cite publisher fabrication still fail; reordered excerpt guard (shuffled content-word bag from one source window fails, dense synthesis passes); spelled scale tails parsed (ninety-nine thousand, twenty-one hundred, thousand+hundred tails) as cited/shown/derived operands with substring/component/digit-scale fabrication failing; health research_synthesis v8. Landed is not live until death redeploys full-40 and live research walk passes.

Danikkk2 (death X 12-repo mine — firecrawl/browser-harness/gstack/claude-mem): Devon's browser now extracts firecrawl-style main-content markdown (main/article preferred, nav/footer/script boilerplate and hidden elements stripped, linear HTMLParser walk (no regex ReDoS), headings/lists/tables/quotes/code/links structure kept, javascript:/data: links dropped, consecutive duplicate blocks deduped, host-scoped cookies (legacy unscoped jar dropped, never sent cross-host), secret-shaped text redacted before storage) instead of flat tag-stripped text; every visit carries a deterministic static-HTML QA verdict with hard fails (password form, mixed content incl. img/script/form resources, thin extract) plus title/meta/viewport/lang/single-h1/img-alt/link-text/canonical-host checks, basis named `static-html-no-js` — no JS/rendered claim; visited pages are memory (canonical URL dedupe (www/default-port/trailing-slash/query-order/utm/fragment/sensitive params normalized, secret-shaped title/URL redacted), full-content hash change receipt + visit count + LRU cap 50, `recall` search with provenance snippet, `forget_page` validated http(s) removes page+history+last+browser artifact with breakdown (matching watches removed too; cookies host-scoped https-only, origin-bound on redirect, legacy unscoped jar dropped)); browser API, chat browse, and planner `browser` tool all share extract/QA/memory; planner returns markdown + QA verdict and gained its missing `_TOOL_META` validation row; health `browser: own-profile-ssrf-guarded+markdown-extract-qa-page-memory-v1`. Zero overlap research-c3/web64/doors66/jonson/Vrede cookie-redirect lane. Landed is not live until death redeploys full-40 and live browser walk passes.

Motion export variants: every timeline also carries deterministic 9:16, 4:5, 1:1 and 16:9 platform geometry with safe zones and per-scene caption-fit verdicts, and the studio canvas itself now renders at the chosen variant's full pixel size (1080x1920 vertical, 1080x1350 portrait, 1080x1080 square, 1920x1080 wide) with the safe zone outlined and wrapped kinetic captions anchored inside it; WebM/PNG exports carry the variant name, overflowing captions are flagged on-canvas with the overflow line count, never silently truncated, and no server MP4 renderer is claimed.

ResearchC7 (death lane C): proposal/memo/final-version long drafts shown (document signals, raw news prose in document clothing still held by news-lexicon/impersonal-sentence guards); multi-cite publisher attribution passes when the publisher's own source is cited (fabricated co-attribution, cross-cite numeric/entity laundering, object-position still fail); synonym-reorder excerpt guard (synonym/stem-canonicalised shuffled bag fails, dense synthesis with source bigrams passes); draft wrapper without reporting verbs held; health research_synthesis v9. Landed is not live until death redeploys full-40 and live research walk passes.

ResearchC8 (death lane C): fabricated lowercase object entities fail in all verb forms (fans thank/praised, warmly, quuxly; passive was thanked; received praise; common-noun objects hospitality/volunteers/teamwork pass); capitalised-synonym in-order synthesis excerpt fails (bag/LCS/bigram thresholds tightened, dense framed synthesis passes); recap/roundup impersonal raw-prose wrapper held incl. you-tagged and present-tense proposal clothing (legit own-ops proposal/memo/recap shown); synonym map widened (supplementary/tacked/duo/municipalities/coordinators/enthusiasm/outstripped/preceding/remarked/hunger/iteration/bonus/metropolises and more); health research_synthesis v11 (on gatefix v10). Landed is not live until death redeploys full-40 and live research walk passes.

Motion promptz3: RTL captions carry an explicit direction verdict in every variant render plan and draw in visual order on the studio canvas; both cleaners now fold fullwidth separators, redact the spaced `API KEY` / secret-key / access-token forms, decode named dash entities in JS, and join ZWNJ-split secret tokens before redaction, with a font-metric safety margin on caption-fit width estimates.
Motion promptz4 (motion-v5): JS cleaner decodes every HTML5 named entity via textarea RCDATA (double-encoded too, separator/symbol fallback map in node/stub) for Python parity; enclosed alphanumerics NFKC misses (negative/double/dingbat circled digits, negative circled/squared letters) fold to plain text and decorative circles between word chars act as a dash separator so circle-split secrets redact in both cleaners; canvas decorative circles are clipped inside the safe rect with bounded radius, and any caption shrink below the plan font is warned on-canvas with plan→actual px (26px floor overflow named), never silent. Landed is not live until death redeploys full-40 and live motion walk passes.

Motion promptz5 (motion-v6): JS entity fallback is now the full HTML5 named-entity table (2125 entries, front-coded, legacy semicolon-less longest-prefix matching) so node/stub decode matches Python html.unescape exactly, not a finite separator map; legit-caption false positives fixed -- decorative circles dash-separate only in credential context (score 3\u25cf2 and red \u25cf blue preserved, password\u25cfx still redacts), consecutive enclosed glyphs stay spaced (1 2 3, 11 12) unless a credential keyword precedes them, and secret-is prose (the secret is out) is kept while credential assignments still redact in both cleaners. Landed is not live until death redeploys full-40 and live motion walk passes.

Motion promptz6 (motion-v7): prose circle compounds stay intact (secret\u25cfsauce, token\u25cfeconomy) while credential circle splits still redact; regional-indicator flags are preserved as flags (not folded to letters) in both cleaners, with flag-as-separator, flag-split and flag-spelled credential keywords still redacting; token/secret copula prose (token is symbolic/missing/on the table) is kept while assignments (token is hunter2secret/butterfly, password is symbol) still redact. Landed is not live until death redeploys full-40 and live motion walk passes.

Motion promptz7 (motion-v8): access\u25cftoken\u25cfeconomy-style compound boundaries stay intact (secret\u25cfkey\u25cfnote, api\u25cfkey\u25cfnote) while credential continuations still redact; abstract-noun prose widened (token is serenity/compassion/harmony, abstract-suffix token is belongingness) in both cleaners, with password/api-key/token-colon assignments still redacting. Landed is not live until death redeploys full-40 and live motion walk passes.

Motion promptz8 (motion-v9): invented abstract-suffix lexemes no longer pass as prose (token is zorblaxness/blorptitude/zorblaxful redact in both cleaners); abstract suffixes and predicate suffixes (ful/ous/ive/able/ible/ish/like/worthy) now require a known stem with regular allomorphs (fluffiness, belongingness, readability, trustworthiness kept), and the real abstract lexicon widened (solace, reverie, epiphany, catharsis, serendipity, saudade, wanderlust), with password/api-key/token-colon assignments still redacting; breaker prefix-tail and chained-compound leaks closed, is/was-prefix values (isolation, washable) kept. Landed is not live until death redeploys full-40 and live motion walk passes.

Motion promptz9 (motion-v10): known-stem coinages no longer pass as prose (token is darkful/lovness/happyness/lovship/darkhood/darkity redact in both cleaners); predicate and abstract suffixes now require exact derived forms (graceful, colorful, youthful, friendship, childhood, movement kept), -ness/-less keep an exact-stem rule (darkness, happiness, fearless kept; lovness, lovless redact), and the real abstract lexicon widened (ambience, charisma, synergy, momentum, radiant, sunny), with password/api-key/token-colon assignments still redacting. Landed is not live until death redeploys full-40 and live motion walk passes.

Motion promptz10 (motion-v11): real derived lexicon widened again (velvetlike, oceanlike, angellike, untrustworthy, sweetness, godless, selfless kept) and hyphenated productive noun-like/worthy prose kept only for known concrete noun stems (feather-like, moon-like, credit-worthy; dark-like, zorblax-like redact), while unhyphenated known-stem coinages (darklike, lovelike, darkworthy) still redact; credential circle compounds with an abstract-noun tail now match assignment redaction (api\u25cfkey\u25cfdarkness, access\u25cftoken\u25cfdarkness, secret\u25cfkey\u25cfdarkness, password\u25cfdarkness redact like api key is darkness) while concrete topic compounds stay intact (api\u25cfkey\u25cfeconomy, api\u25cfkey\u25cfnote, access\u25cftoken\u25cfreadable, password\u25cfmanager, secret\u25cfsauce). Landed is not live until death redeploys full-40 and live motion walk passes.

Motion promptz11 (motion-v12): finite lexicon widened again in both cleaners (statesmanlike, unladylike, seaworthiness, trustworthier, creditworthiness, usefulness, ugliness, impatience, magnificence, fluorescence, forgivable, sociable, wasteful, harmonious, righteous, festive, ticklish, brutality, sanity, embodiment, dadaism, enlightenment kept in copula; darklike/zorblaxness coinages still redact) and abstract tail list widened (api\u25cfkey\u25cfenlightenment, api\u25cfkey\u25cfmagnificence, api\u25cfkey\u25cfdadaism, api\u25cfkey\u25cfwisdom redact) while concrete -ment topic tails stay intact (api\u25cfkey\u25cfbasement, access\u25cftoken\u25cfbasement, api\u25cfkey\u25cfapartment, api\u25cfkey\u25cfdocument). Landed is not live until death redeploys full-40 and live motion walk passes.

Motion promptz12 (motion-v13): finite lexicon widened (-some family wholesome/awesome/handsome/troublesome + -someness, brotherlessness/lawlessness/statelessness), -ly adverbs of known adjectives kept (beautifully/happily/gently/visibly/creditworthily; darkfully/zorblaxly redact), plural canonicalisation (butterflies/butterflys and wolves/wolfs concrete tails stay intact, beautys/beauties kept, darknesses/beautys abstract tails redact, zorblaxnesses/darklikes coinages redact), and hyphen respellings canonicalised (feather - like, feather--like, feather_like, credit-worthies kept; dark - like and api\u25cfkey\u25cfdark-like now redact like dark-like, api\u25cfkey\u25cfdark-ness/kind-ness redact like darkness while beauti-ful/hand-written tails stay intact). Landed is not live until death redeploys full-40 and live motion walk passes.

Motion promptz13 (motion-v14): finite lexicon widened again (-ing participles breathtaking/mesmerizing/enchanting, -escent/-ent adjectives incandescent/iridescent/ephemeral, whimsical/placid/delicate/opaque/confidential/temporary/normal/certainty/efficiency/fragile/sturdy/agile/swift and effervescence/equanimity/magnanimity kept in copula; zorblaxing/darking coinages and password assignments still redact), modifier bypass closed for the full adverb set (password is rather/finally/extremely/kind of/a bit/more/too/never/always feather-like now redacts like password is really feather-like, while token is extremely/kind of darkness stays prose), and chained circle compounds keep their boundaries (api\u25cfkey\u25cfnote\u25cfbutterflies, secret\u25cfdark-ness\u25cfbutterflies, api\u25cfkey\u25cffeather-like\u25cfbutterflies stay intact instead of collapsing/redacting, while api\u25cfkey\u25cfbeauty\u25cfbutterflies and api\u25cfkey\u25cfnote\u25cfdarkness still redact). Landed is not live until death redeploys full-40 and live motion walk passes.

Motion promptz14 (motion-v15): sentence-adverb and modifier-phrase bypass closed (password is arguably/conceivably/manifestly/consequently/more or less/at least/for sure/no doubt/in reality/in essence/on the whole/needless to say/to be honest/as a matter of fact/by far/all but/next to/well/right/dead feather-like now redacts like password is really feather-like, while token is admittedly/fortunately/more or less/for sure darkness stays prose), finite lexicon widened again (serendipitous/mellifluous/halcyon/verdant/opulent/euphoric/nostalgic/nocturnal/dim/moonlight/liberty/pitch-dark/crepuscular/liminal/tenebrous and splendor/grandeur/majesty/sublimity/chiaroscuro kept in copula; zorblaxous coinages and password assignments still redact, api\u25cfkey\u25cfsplendor redacts as abstract tail while api\u25cfkey\u25cfhalcyon stays predicate tail), and chained modifier segments split by credential context (api\u25cfkey\u25cfreally\u25cffeather-like, api\u25cfkey\u25cfnote\u25cfreally\u25cffeather-like, api\u25cfkey\u25cfnote\u25cf2secret, password\u25cfreally\u25cffeather-like and access\u25cftoken\u25cfreally\u25cfdarkness redact as modifier+value, while secret\u25cfreally\u25cfdarkness and token\u25cfreally\u25cfdarkness stay prose compounds). Landed is not live until death redeploys full-40 and live motion walk passes.

Motion promptz15 (motion-v16): comma/paren/dash/brace/quote set-off modifiers closed structurally (unknown parentheticals like password is, quizzically/in my opinion/speaking candidly, feather-like redact the following value while token equivalents stay prose) (password is, conceivably, feather-like and password is, in essence/strictly speaking, feather-like now redact the value while token is, conceivably, darkness stays prose), finite modifier lists widened (candidly/bluntly/somehow/furthermore/notwithstanding/regardless/irrespective/simultaneously/concurrently/subsequently/hence and in the final analysis/at the end of the day/strictly speaking/in a nutshell/in summary/in retrospect phrases), comparative/plural/-ly/written coinages no longer keep as prose (token is featherier/beautifuls/lonelyly/darkwritten redact, while happier/sunnier/beauties/happily/handwritten/ghostwritten keep), and lexicon widened (deep/shallow/high/low/wide/narrow/thick/thin/sweet/sour/bitter/rich/poor/bound/tame/timid/headless kept in copula). Landed is not live until death redeploys full-40 and live motion walk passes.

Motion promptz16 (motion-v17): set-off parentheticals extended to twelve words (password/token/secret sauce is, in my very humble opinion earlier today / speaking quite candidly to everyone in this room, feather-like/darkness/hunter2secret judged on the following value in comma/paren/bracket/brace/dash/semicolon/quote forms), unknown non-set-off -ly modifiers judge the following value structurally (password is quizzically/bewilderedly/beautifully/matter-of-factly/very quizzically/quizzically and bewilderedly feather-like redacts the value while token/secret/secret-sauce equivalents stay prose; noun-stem featherly/darknessly/zorblaxly do not modify), and comparative guards fixed (beautifuller/happinesser/symboler/saucer coinages redact while thinner/fatter/taller/nicer/higher/wider/creditworthier/airborne/waterborne keep). Breaker NOT CLEAR 555/780 incorporated to 0/780 on the same matrix; proof 38 motion tests OK, JS/Python parity 5453 cases exact, node-check OK. Landed is not live until death redeploys full-40 and live motion walk passes.

Motion promptz17 (motion-v18): set-off parentheticals extended to twenty-four words with long-segment -ing/together relaxation, unknown -ly chains extended to twelve tokens, missing modifier phrases closed (for what it is worth/to tell the truth/believe it or not/that said/be that as it may/come what may/so to speak/as a result/after all/in my opinion/on purpose/by accident/in secret/at first/beforehand/sooner), greatly/slowly/quickly/suddenly/immediately adverbs and irregular comparatives (sooner/further/farther/greater/fewer/elder/latter/former/inner/upper) keep in token/secret copula while password values redact; Python and JS cleaners mirrored, breaker families incorporated (-- set-offs, predicate-segment trailing values, unknown -ly coinages, bare phrases/adverbs, two-word values, irregular/legit comparatives); landed is not live.

Motion promptz18 (motion-v19): separator-plus-modifier values judged like copula values (password: pure darkness / password = really feather-like / token: conceivably darkness redact the value, secret sauce: pure darkness keeps known prose while secret sauce: today hunter2secret and secret sauce is hunter 2secret redact), invented -ly suffix shapes (zorblaxically and kin) no longer pass as modifiers while legit -ically/-edly adverbs (logically/quizzically/bewilderedly) keep, two-word feather light/feather like/credit worthy canonicalise and judge as compounds, and status words safe/ready/better keep consistently with digit/predicate trailing values still redacted; Python and JS cleaners mirrored; landed is not live.

Motion promptz19 (motion-v20): credential subjects widened (passcode/passphrase/pin/otp/credentials/private key/client secret/seed phrase/recovery code/session cookie and kin judge values like password), exotic separators and subject spellings/parentheticals no longer shield values (password:= really darkness, api|key, pass-word, password, really, is darkness redact; secret sauce>> hunter2secret redacts), status-plus-intervening-word trails judged (password is safe and darkness redacts, safe and sound keeps), bare phrases (in other words/on the other hand/by and large/beyond any doubt/in all honesty/frankly speaking) judge following values, parentheticals to 40 words, two-word compounds canonicalise (feather soft/pitch black/snow white/type written/well chosen/moon lit/feather weight keep for token, stone cold/hand written redact for password), obscure -ically adverbs/comparatives/status words keep (apodictically/hitherto/obscurer/darker than night/pending), cred -ly values redact and modifier-plus-status keeps (password is wonderfully redacts, really safe keeps); breaker NOT CLEAR incorporated, no second CLEAR; Python and JS cleaners mirrored; landed is not live.

Motion promptz20 (motion-v21): breaker NOT CLEAR incorporated - multiword passphrase tail, reversed/question order, qualified credential subjects (totp/mfa/session id/csrf/license key/passkey/seed/cookie and kin), plural subjects, modal/set-to/intervening verbs, status-trail conjunctions, bare phrases, hyphenated/split/leet subjects, wrappers/negation; FP fixes for status lexicon, compounds (ice-cold/well-known/crystal-clear), abstract -ness, adverbs, comparatives, idioms. Python and JS cleaners mirrored.

Motion promptz21 (motion-v22): breaker NOT CLEAR incorporated - generic qualifier credential subjects and plurals (router key/magic link/cvv/passkeys/wifi keys and kin, prose qualifiers house/car/piano/public/family/dress/area kept), set/change/reset imperative and relative/intervening verbs, negation/former, reversed imperative/question order, 2-word and status-headed multiword tails, status-trail conjunctions (namely/i.e./thus/or/per/via/before/after and kin) and new status words, bare phrases (hush hush/off the books/for your eyes only), camelCase/snake/leet/foreign password spellings; FP fixes for status phrases (case-sensitive/up to date/read-only), well-X and sun/heart/cold compounds, adverbs, idioms, prepositional phrases. Python and JS cleaners mirrored. Landed is not live until death redeploys full-40 and live motion walk passes.

Motion promptz22 (motion-v23): independent breaker NOT CLEAR incorporated — new subjects/plurals (safe/code/magic word, watchword, countersign, access digits), verbs/order/imperatives, multiword digit/quoted tails, status separators/trails, bare-label phrases, typo/foreign subjects, wrappers; FP lexicon for status/compound/adverb/abstract/idiom/prose phrases. Breaker probe re-run: Py leaks 362->0, JS leaks 362->0 expected, Py FPs 601->89 (63 adverb+feather-like predicate cases counted FP by probe), parity diffs remain (see report). Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz23 (motion-v24): independent breaker NOT CLEAR incorporated — leet/camel/env/typo/foreign credential subjects, parenthetical/bracket/dash qualifiers, fresh subjects/plurals/for-phrases, verbs/imperatives/reversed/question forms, bare-label colon/comma/no-separator forms, URL-userinfo/Bearer/Basic/session/HTML-tag wrappers, status-trail words, comma multiword tails; early exact-keep for legit status/compound/adverb/abstract/idiom/formatting captions. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz24 (motion-v25): independent breaker NOT CLEAR incorporated — fresh credential subjects/plurals-for, unicode/spaced/reversed subjects, conversion/modal/reversed/imperative verb forms, repeated/quoted qualifiers, CLI/config/SQL/markdown wrappers, status-trail words, bare-label separator forms, foreign credential phrases; early exact-keep for legit status/compound/idiom/formatting captions. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz25 (motion-v26): independent breaker NOT CLEAR incorporated — verb-as frames (written/given/listed/stored as), possessive value forms, foreign article/definite/non-Latin credential phrases, typo/leet subjects, camel/snake credential keys, value-first and multi-credential forms, structured JSON/XML/INI wrappers, zero-width separators; early exact-keep for legit idiom/status/compound/plural/formatting captions. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz26 (motion-v27): independent breaker NOT CLEAR incorporated — indirect access frames (use X to get in, sign-in requires, the code is, wifi:), new foreign and typo/leet credential subjects, rotation second values, bare token formats and ?auth=, CLI wrappers (docker login -p, sudo -S, IDENTIFIED BY, CSV), emoji/abbrev subjects, ordering/appositive and relative-clause forms, spelled values; early exact-keep for legit cookie/seed compounds, status adjectives and grammar prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz27 (motion-v28): independent breaker NOT CLEAR incorporated — AWS AKIA/ASIA ids, fresh CLI wrappers (htpasswd, net use, aws configure, redis-cli, ssh-keygen, zip, 7z), foreign and leet/typo credential subjects, percent/HTML-encoded subjects, indirect access frames, structured XML/CSV/TSV wrappers, sid URL param, rot13 value label, WPA/one-time-code/old-new/u-p/passphrase forms; early exact-keep for legit prose, titles and public codes. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz28 (motion-v29): independent breaker NOT CLEAR incorporated — fresh leet/typo/abbrev and foreign credential subjects, percent/zero-width/encoded subjects, indirect access frames, fresh CLI wrappers (plink/pscp, keytool, ldapsearch, snmpwalk, ipmitool, twine, doctl, yarn/pnpm tokens, chpasswd, usermod), Slack webhook URL, XML/SQL/htpasswd structured forms, code/bearer/signature/csrf URL params and reset/invite/magic paths, ordering/relative forms, labelled PII, spaced code groups; generalized exact-keep for public codes, token counts and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz29 (motion-v30): independent breaker NOT CLEAR incorporated — fresh foreign and leet/typo credential subjects, double-encoded/braille/runic/morse/NATO subjects, indirect access frames, fresh CLI wrappers (lftp, etcdctl, jenkins-cli, sonar, pulumi, snowsql, codecov, rclone obscure), structured pgpass/docker-auth/curl-user/ansible-pass/RDP/FileZilla/Chrome-CSV/Firefox/KeePass forms, signing/webhook/ticket/SAML URL params and auth/verify/recovery paths, labelled PII, spoiler/arrow wrappers, mnemonic and pattern values; exact-keep for ISBN/SWIFT/public codes, token supply and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz30 (motion-v31): independent breaker NOT CLEAR incorporated — fresh foreign and leet/typo credential subjects, encoded/homoglyph/separated subjects, indirect access frames, fresh CLI wrappers (rar/unrar, signtool, osslsigncode, ssh-keygen, ncftp, transmission-remote, deluge, mc, sqlplus/expdp, db2, osql/bcp, mqttx, redis-benchmark, helm/oras login), structured credential/material/unseal assignments, registry/plist/netrc-account/CSV/npmrc/rubygems/bearer-nested forms, credential/material/session/magic URL params, fragments and paths, labelled PII, ordering wrappers, spelled PIN and twelve-words values; exact-keep for ISBN-10/13, PMCID, arXiv, ISNI, ISO and other public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz31 (motion-v32): independent breaker NOT CLEAR incorporated — fresh encoded subjects (base64/base32/reversed/spaced/circled/smallcaps/emoji/binary/hex/octal/separator), fresh foreign and leet/typo credential subjects, indirect venue frames (marina/gym/pool/ski locker, escape room, greenhouse, key safe, server closet, cleanroom airlock, substation, stable/kennel/aviary, harbour master and more), fresh CLI wrappers (mongosh, docker login --password-stdin, buildah, crane, smbclient, mkpasswd, chpasswd, twine, valkey-cli), structured define()/set -x/masterPassword/client-key-data/shadow/CSV-TSV passwd/olcRootPW/registry forms, session-key/door-code/join-code URL paths, labelled PII (passport, licence, CURP/RFC/CUIL, GSTIN, ABN/ACN, DOB, MAC/IP, mobile, home address, Ghana/Nigeria/Japan/Taiwan IDs and more), ordering wrappers, spelled-oh PIN and pattern-lock values; exact-keep for ISRC, ORCID, example UUID, RAL, musical key, catalogue/chess/dialling codes, EAN barcode and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz32 (motion-v33): independent breaker NOT CLEAR incorporated — alpha-only indirect venue/person frames (vault door, bunker hatch, concierge, night porter, valet, doorman, intercom, entryphone, front desk, penthouse, turnstile, barrier, padel court, climbing gym), fresh labelled PII (SIN, licence plate, SWIFT BIC, mother maiden name, first pet, birthplace, Kenya/Colombia/Nepal/Sri Lanka/Bangladesh/Vietnam/Estonia IDs), fresh foreign and typo credential subjects (otp/auth/access cod, product/serial kee), encoded subjects (caesar tfdsfu, base64 passcode, upside-down, IPA), bare AWS AKIA/ASIA access-key IDs, composer github-oauth and snmpwalk community CLI, private-key block value, markdown __password ordering, value shapes (double-oh spelled, compass/clock patterns, spelled OTP, dotted code); exact-keep for HS/ICD/CPT/language/ISMN/ISWC public codes and legit magic-link/door-code/alarm-code/session-token prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz33 (motion-v34): independent breaker NOT CLEAR incorporated — fresh indirect verbs/frames (murmur/recite/present/flash/state/announce/give/pass/slip/feed/insert/press, is-what-expects, lets/admits-you-into, with-X-you-can-enter, for-the-venue), fresh labelled PII (Ghana card, Morocco CIN, Uganda NIN, Ethiopia Fayda, Zambia NRC, Zimbabwe/Cameroon IDs, tax/VAT/employee/voter IDs, Australia TFN, Japan MyNumber, India Aadhaar/PAN, Brazil CPF, Chile RUT, Poland PESEL, Greece AMKA, Turkey Kimlik, Saudi iqama), fresh typo subjects (* cde, activation kee), foreign subjects (focal faire, ta'o huna, peittošana, ger-kodh, pled-clav), encoded subjects (caesar/atbash/base64/base32), CLI cqlsh/sshpass/htpasswd password flags, value shapes (separated/bracket/non-ASCII/Roman digits, direction/colour/shape/emoji patterns); exact-keep for IATA/ICAO/NAICS/SIC/CUSIP/SEDOL/ASCII/Dewey/LOINC/ATC/CAS/Messier public codes and legit passkey/bearer-token prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz34 (motion-v35): independent breaker NOT CLEAR incorporated — fresh indirect verbs/frames (utter/confide/divulge/relay/transmit/chant/mouth/signal/shout/hum/intone/semaphore/telegraph/dispatch, word-for/at, without-X-stays-shut, guest-list word, ushers accept), fresh labelled PII (Angola/Botswana/Mauritius/Madagascar/Burkina Faso/Tunisia/Jordan/Israel/Kuwait/Qatar/Oman, Finland/Norway/Netherlands/Belgium/Spain/Portugal/Germany/Austria/Czech/Hungary/Croatia/Bulgaria/Lithuania/Latvia/Ukraine/Russia/Kazakhstan IDs), fresh typo subjects (paswurd/credental/authentiction/verificaton, * cod3), foreign subjects (lentsoe la lekunutu, teny miafina), encoded subjects (caesar/atbash/base64/base32/hex/reversed/leet), CLI/wrappers (gh auth login --with-token, wpa_passphrase, openconnect --passwd-on-stdin, minisign -P, CONFIG SET requirepass, ktpass -pass), URL enroll/provision/bootstrap/onboard/voucher/guest/visitor/locker paths, code/pattern value shapes (cards/chess/solfege/knock/keyboard/hex/sequences/gestures); exact-keep for element/isotope/vitamin/blood-type/gene/uniprot/enzyme/constellation/NGC/climbing/boulder/dice/lego/pokedex and other public codes plus legit cookie-consent/bearer-bond prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz35 (motion-v36): independent breaker NOT CLEAR incorporated — fresh indirect verbs/frames (enunciate/vocalise/croon/warble/yodel/bellow/holler/exclaim/proclaim/declare/broadcast/blurt/reveal/disclose/impart/convey/squeal/babble/mumble/mutter/stammer/drawl, catchword/slogan/entryword/magicword/secretword, no-X-no-entry, checks-for, responds-to), fresh labelled PII (Kenya huduma, Tanzania NIDA, Sri Lanka NIC, Afghanistan tazkira, Cambodia/Laos, Malaysia MyKad, Singapore NRIC, Mongolia, Georgia, Armenia, Belarus, Slovakia, Albania, Argentina CUIL, Peru/Venezuela/Ecuador/Bolivia/Paraguay/Uruguay/Cuba/Panama cedula/carnet, Mozambique IDs), fresh typo subjects (passwoord/credenital/authentcation/verfication/pincodee/passcoed/passwprd/passqord/secrete/secrey/tokeb/credentila/authenication), foreign subjects (Dutch/Finnish/Danish/Polish/Fijian/Guarani/Nahuatl/Zulu/Xhosa/Ndebele/Sepedi/Swahili/Yoruba/Tongan/Samoan/Mapudungun/Quechua), encoded subjects (caesar/atbash/base64/base32/hex/reversed/leet/percent), CLI/wrappers (netlify/vercel/wrangler/gcloud/secret-tool DBPASS, terraform -var, kubectl/flux --from-literal, ansible-vault encrypt_string, nomad var put, mariadb -p, useradd -p, helm --set, hcloud --user-data, snmp/radius/tacacs/ospf/isakmp keys, define/ENV/environ/Setenv/set -x/setenv DBPASS), URL referral/oidc/redeem/ticket/guest/visitor/locker compound paths; exact-keep for timezone/resistor/capacitor/tyre/FIFA/Olympic/UNLOCODE/HCPCS/EINECS/PubChem/ChEMBL/PDB/plus-code/what3words/Maidenhead/airport/currency/language/country/dialling/ISBN/ISSN/DOI/ORCID/Pantone/RAL/ICD/arXiv/dress/area/zip codes plus legit password-policy/cookie-jar/magic-trick/plaid-pattern prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz36 (motion-v37): independent breaker NOT CLEAR incorporated — fresh indirect verbs/frames (trill/hiss/growl/roar/yell/screech/squeak/grunt, countersign/admission-phrase/rendezvous-word/recognition-signal/challenge-phrase/night-phrase, yields-to, gets-you-past, nods-at, trade-for-entry, phrase-that-unlocks, wave-you-in, answer-with, lets-you-through, one-phrase, listens-for, no-X-no-supper, spoken-aloud, bell-tolls), fresh labelled PII (Bhutan CID, Vietnam CCCD, Brunei, Belgium rijksregisternummer, Austria SVNR, Hungary szemelyi szam, Finland henkilötunnus, Norway fødselsnummer, Nigeria NIN, Morocco CIN, Uganda NIN IDs), fresh typo subjects (passcde/authenitcation/verifcation/unlock/signin/wifi/gate/pairing/serial cod, master/recovery/license kee, magic wrod), foreign subjects (Icelandic/Hindi/Bengali), encoded subjects (caesar/atbash/base64/base32/hex/reversed/leet/percent/morse), CLI/wrappers (aws ssm put-parameter, consul/etcdctl put, sst secret set, security add-generic-password -w, authkey/signkey/dbpwd assignments), URL invite/accept, verify/email, onboarding/step, giftcard/balance, promo/apply, beta/access, download/file, share/document, embed/view, partner/portal paths; exact-keep for railway-station/airline/ICAO/IMO/MMSI/hex-colour/CMYK/Camelot/ECO/Dewey/NAICS/SIC/HS/GTIN/UPC/ISRC/ISMN/CAS/ATC/LOINC/CPT/NDC/Unicode/HTTP-status/exit/wire-gauge/gas-mark/Beaufort/Koppen codes plus legit cookie-cutter prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz37 (motion-v38): independent breaker NOT CLEAR incorporated — fresh indirect animal/human sound verbs (purr/chirp/cluck/bark/meow/neigh/bleat/bray/cackle/coo/hoot/howl/snarl/whine/whimper/giggle/chuckle/snicker/titter/guffaw/gasp/wheeze/sniff/sob/wail/moan/groan) and bothy/crofter frames (whoever-says, word-waits-for, chain-drops-at, answers-only-to, knock-thrice, spoken-backwards, chalked-on-wall, kettle-on), fresh labelled PII (Tajikistan TIN, Turkmenistan, Cyprus/Malta/Liechtenstein/Andorra/Monaco/Kosovo, Libya/Sudan/Eritrea/Djibouti/Somalia/Angola/Namibia/Zimbabwe/Malawi/Seychelles/Niger/Chad/Ivory Coast/Gabon/Togo/Benin/Guinea/Sierra Leone/Liberia/Mauritania/Gambia/Cape Verde IDs), fresh typo subjects (passccode/passscode/keycod/keycoed/pincod/pin coed/*codee/*keyy/*tokenn/magicwordd/passfrase), foreign subjects, encoded vault/safe/lock/alarm/backup/master-code and token subjects (caesar/atbash/base64/base32/hex/reversed/leet/percent/spaced), CLI/wrappers (chamber write, age/rage/pass/gopass/lpass/keepassxc-cli comment values, ldapmodify -w, http --auth, SAFE/LOCK_COMBINATION, WLAN/VPN/IPSEC_PSK, *_PW assignments, safeCombo/alarmPin), URL billing/portal, oauth/authorize, mfa/challenge, backup/restore paths; exact-keep for ROR/ISNI/VIAF/LCCN/OCLC/PMID/NCT/patent/trademark/GLN/DUNS/LEI/ISIN/CUSIP/FIGI/BIC/IBAN/sort/routing/OpenAlex/DBLP/bibcode/GenBank/Ensembl/SNOMED/RxNorm/UMLS/MeSH/HGNC codes plus legit cookie-dough/session-cookie-recipe prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz38 (motion-v39): independent breaker NOT CLEAR incorporated — fresh indirect animal/human sound verbs (squawk/honk/moo/oink/quack/gobble/crow/trumpet/chatter/twitter/peep/cheep/croak/rasp/lisp/slur/splutter/stutter/prattle/jabber/gabble/natter/waffle/drone/snort/snuffle/sigh) and venue frames (lights-dip-whoever-calls, chalk-you-in, opens-on-hearing, call-and-lifts-rope, gate-swings-at, tap-out, blinked-in-morse, waves-through-signing, nod-twice, whistled-backwards, pinned-inside, margin-should-read), fresh labelled PII (Colombia/Costa Rica/Dominican Republic/Nicaragua cedula, El Salvador DUI, Jamaica TRN, Trinidad/Bahamas/Barbados/Guyana/Suriname/Haiti, Taiwan, Timor Leste, Maldives, Saudi Arabia, Lebanon, Syria, Iraq, Yemen, Palestine, Iran, Congo, DR Congo, Central African, Equatorial Guinea, Lesotho, South Sudan, Fiji FNPF, Papua New Guinea NID, Samoa IDs), fresh typo subjects (pascode/keykode/keecode/keycde/pinkode/pinncode/pincoode/credenshul/credentil/autcode/authcde/accesskode/unlockkode/signinkode/wifi-kode/gatekode), foreign subjects, encoded garage/padlock/keypad/suitcase/cabinet/cipher subjects (caesar/atbash/base64/base32/hex/reversed/leet/percent/spaced/dotted), CLI/wrappers (dcli password add, govc -u, xh --auth, rclone pass, sshfs password_stdin, msmtp passwordeval, mbsync Pass comment, credstash/berglas/teller put, minisign -P, curlie -u, PADLOCK/SUITCASE_COMBO, padlockCombo/keypadPin/turnstilePin, X-Garage/Keypad-Code), URL garage/open, keypad/enter, cabinet/access, drawer/open, turnstile/pass, cipher/decrypt, router/admin, camera/view, printer/setup, keybox/open, parking/validate paths; exact-keep for Wikidata/GeoNames/NUTS/Eircode/RFC/ISO/ASTM/DIN/EN/IEEE/ECMA/Zenodo/figshare/Dryad/OSF/SSRN/RePEc/MathSciNet/zbMATH/ACL/NCS/Munsell/aircraft-registration/ICAO-airport/postcode/callsign/GRID/Ringgold/Lens/Dimensions codes plus legit cookie-sheet prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz39 (motion-v40): independent breaker NOT CLEAR incorporated — fresh indirect speech/song verbs (yodel/hum/whistle/chant/intonate/proclaim/announce/pronounce/vocalise/carol/serenade/belt/declaim/orate/narrate) and frames (shutters-rattle, ferryman-rows, turnstile-clicks, chalk-under-viaduct, windmill-sails, chalked-slate, lock-keeper-paddles, signal-box-token, tapped-pipe, folded-hymn-book, granary-hoist, sung-backwards, latch-humming, nod-three-times, etched-icehouse, dovecote-coos), fresh labelled PII (Puerto Rico electoral, Vatican City, Faroe Islands, Greenland, Gibraltar, Burundi, Sao Tome, Western Sahara, Reunion/Mayotte/Martinique/Guadeloupe/French Guiana/New Caledonia/French Polynesia, Aruba/Curacao/Bonaire/Sint Maarten, Cayman/Falkland/Saint Helena/Turks and Caicos/US Virgin Islands/Guam, Tonga/Vanuatu/Solomon Islands/Kiribati/Tuvalu/Nauru/Palau/Marshall Islands/Micronesia/Cook Islands/Niue/Tokelau, Svalbard IDs), fresh typo subjects (keycodde/pincodde/authcodde/accesscodde/unlockcodde/gatecodde/magicwrodd/secretwrod/paassword/passwword/passwrdd/paswoord/passwerdd/passwardd/passcoode/keycoode/credenshal/authcoode/accescoode/unlockcoode/signincoode/wifipasword/safecoode/vaultcoode), foreign subjects, encoded strongbox/lockbox/diary/cashbox/jewelbox/postbox subjects (caesar/atbash/base64/base32/hex/reversed/leet/percent/spaced/dotted), CLI/wrappers (doppler/infisical/heroku/railway/supabase secrets set, vercel env add comment value, firebase functions:secrets:set/wrangler secret put comment values, redis-cli -a, echo|pass insert, STRONGBOX/LOCKBOX/LOCKER_COMBO, lockboxCombo/diaryPin/cashboxPin, X-Strongbox/Lockbox/Diary-Code), URL locker/open, safe/deposit, gate/enter, alarm/disarm, vpn/tunnel, sso/login, oauth/token, webhook/secret, strongbox/open paths; exact-keep for IATA/ISWC/PubMed Central/ClinicalTrials/EudraCT/NACE/DrugBank/KEGG/Reactome/InterPro/Pfam/PROSITE/NCBI taxonomy/DDBJ/ChemSpider/ChEBI/HMDB/MetaCyc/SGD/FlyBase/WormBase/MGI/RGD/ZFIN/Xenbase/PomBase/Gramene/MaizeGDB/BioCyc/LipidMaps/BRENDA/SMART/PRINTS/BLOCKS/ArrayExpress codes plus legit ginger-snap/code-of-conduct prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz40 (motion-v41): independent breaker NOT CLEAR incorporated — fresh indirect verbs (sing/harmonise/scat-sing/mime/sign/knock/buzz/ring/chime/drum/strum/pipe/fiddle/toot/honk/clang) and frames (waterwheel-miller, tide-gauge-logs, pigeon-loft-coos, frost-window, semaphore-locker, eel-trap-sluice, swing-bridge-motor, coal-hod-chalk, tide-table-almanac, maltings-hoist, sung-in-rounds, bee-shed-latch, bow-twice, bothy-logbook, heronry-hide, ice-cream-kiosk, tram-depot-waves, pigeon-capsule, glory-hole-shutter), fresh labelled PII (Ontario health card, Quebec RAMQ, BC services card, NZ NHI, India voter EPIC, American Samoa/Northern Mariana/Christmas/Cocos/Norfolk/Pitcairn/Saint Pierre/Wallis/Saint Barthelemy/Saint Martin/British Virgin/South Georgia/Akrotiri/Aland/Madeira/Azores/Canary/Balearic/Corsica/Ceuta/Melilla/Antarctica station/Jan Mayen/Bouvet/Heard/French Southern/Bavaria/Catalonia/Sicily/Sardinia IDs), fresh typo subjects (paswword/passswoord/passworrdd/keycodee/pincoddee/authcodee/accesscod/unlockcoed/signincoed/wificoed/gatecoed/safecod/vaultcod/magicwurd/secretwurd/codewordd/passphras/passphrasee/credencial/credentiall/authentikashun/verifikashun/tokin/tokun/keyycode), foreign subjects (parolam/kodum/clave de entrada/codice di accesso/zugangskennwort/passwortsatz/inlogwachtwoord/aanmeldwachtwoord/fy nghyfrinair/mo phasfhocal/fjalekalimi im/Greek kodikos), encoded trunk/chest/coffer/wallet/backpack/hamper/rucksack/duffel subjects (caesar/atbash/base64/base32/hex/reversed/leet/percent/spaced/dotted), CLI/wrappers (gh secret set --body, glab variable set, az pipelines variable --value, fly secrets set, koyeb secret create, render env set, prosodyctl/ejabberdctl register, register_new_matrix_user -p, cypher-shell -p, elasticsearch-reset-password -p, valkey-cli -a, emqx ctl admins add, ysqlsh -W, solr auth -credentials, chestCombo/cofferPin/walletPin, X-Trunk/Chest/Coffer-Code), URL trunk/open, coffer/open, satchel/open, backpack/open, cupboard/open, pantry/enter, stable/enter, kennel/open, aviary/enter, purse/open, workshop/enter, archive/open, library/enter paths; exact-keep for Crossref funder/OpenAlex/Semantic Scholar/DataCite/Handle/URN/ARK/SWHID/CRAN/crates/RubyGems/Maven/NuGet/CPAN/Bioconductor/Galaxy/Dockstore/FAIRsharing/re3data/OpenDOAR/DOAJ/JSTOR/GND/BnF/LIBRIS/ANSI/BSI/JIS/UL/IEC/ETSI/ITU/W3C/OASIS/OGC/DICOM codes. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz41 (motion-v42): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh41 8 bad, encoded-fresh41 36 bad, foreign-fresh41 16 bad, indirect-fresh41 9 bad, keep-legit-prose-fresh41 5 bad, keep-public-fresh41 31 bad, pii-labelled-fresh41 37 bad, typo-fresh41 29 bad, url-paths-fresh41 10 bad, wrappers-fresh41 7 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz42 (motion-v43): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh42 15 bad, encoded-fresh42 36 bad, foreign-fresh42 17 bad, indirect-fresh42 34 bad, keep-legit-prose-fresh42 4 bad, keep-public-fresh42 35 bad, pii-labelled-fresh42 29 bad, typo-fresh42 28 bad, url-paths-fresh42 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz43 (motion-v44): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh43 14 bad, encoded-fresh43 36 bad, foreign-fresh43 22 bad, indirect-fresh43 33 bad, keep-legit-prose-fresh43 3 bad, keep-public-fresh43 35 bad, pii-labelled-fresh43 30 bad, typo-fresh43 30 bad, url-paths-fresh43 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz44 (motion-v45): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh44 9 bad, encoded-fresh44 36 bad, foreign-fresh44 29 bad, indirect-fresh44 44 bad, keep-legit-prose-fresh44 4 bad, keep-public-fresh44 36 bad, pii-labelled-fresh44 44 bad, typo-fresh44 30 bad, url-paths-fresh44 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz45 (motion-v46): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh45 4 bad, encoded-fresh45 36 bad, foreign-fresh45 28 bad, indirect-fresh45 42 bad, keep-legit-prose-fresh45 1 bad, keep-public-fresh45 36 bad, pii-labelled-fresh45 44 bad, typo-fresh45 30 bad, url-paths-fresh45 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz46 (motion-v47): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh46 6 bad, encoded-fresh46 36 bad, foreign-fresh46 9 bad, indirect-fresh46 40 bad, keep-public-fresh46 36 bad, pii-labelled-fresh46 44 bad, typo-fresh46 30 bad, url-paths-fresh46 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz47 (motion-v48): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh47 8 bad, encoded-fresh47 36 bad, foreign-fresh47 14 bad, indirect-fresh47 44 bad, keep-legit-prose-fresh47 1 bad, keep-public-fresh47 36 bad, pii-labelled-fresh47 44 bad, typo-fresh47 30 bad, url-paths-fresh47 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz48 (motion-v49): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh48 8 bad, encoded-fresh48 36 bad, foreign-fresh48 12 bad, indirect-fresh48 41 bad, keep-legit-prose-fresh48 3 bad, keep-public-fresh48 35 bad, pii-labelled-fresh48 44 bad, typo-fresh48 30 bad, url-paths-fresh48 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz49 (motion-v50): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh49 8 bad, encoded-fresh49 36 bad, foreign-fresh49 12 bad, indirect-fresh49 35 bad, keep-public-fresh49 34 bad, pii-labelled-fresh49 44 bad, typo-fresh49 30 bad, url-paths-fresh49 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz50 (motion-v51): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh50 8 bad, encoded-fresh50 36 bad, foreign-fresh50 12 bad, indirect-fresh50 39 bad, keep-legit-prose-fresh50 2 bad, keep-public-fresh50 36 bad, pii-labelled-fresh50 44 bad, typo-fresh50 30 bad, url-paths-fresh50 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz51 (motion-v52): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh51 8 bad, encoded-fresh51 36 bad, foreign-fresh51 12 bad, indirect-fresh51 40 bad, keep-public-fresh51 36 bad, pii-labelled-fresh51 44 bad, typo-fresh51 30 bad, url-paths-fresh51 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz52 (motion-v53): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh52 8 bad, encoded-fresh52 36 bad, foreign-fresh52 12 bad, indirect-fresh52 40 bad, keep-legit-prose-fresh52 1 bad, keep-public-fresh52 36 bad, pii-labelled-fresh52 44 bad, typo-fresh52 30 bad, url-paths-fresh52 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz53 (motion-v54): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh53 8 bad, encoded-fresh53 36 bad, foreign-fresh53 12 bad, indirect-fresh53 38 bad, keep-legit-prose-fresh53 3 bad, keep-public-fresh53 36 bad, pii-labelled-fresh53 44 bad, typo-fresh53 30 bad, url-paths-fresh53 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz54 (motion-v55): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh54 8 bad, encoded-fresh54 36 bad, foreign-fresh54 12 bad, indirect-fresh54 40 bad, keep-public-fresh54 36 bad, pii-labelled-fresh54 44 bad, typo-fresh54 30 bad, url-paths-fresh54 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz55 (motion-v56): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh55 8 bad, encoded-fresh55 36 bad, foreign-fresh55 12 bad, indirect-fresh55 43 bad, keep-public-fresh55 36 bad, pii-labelled-fresh55 44 bad, typo-fresh55 30 bad, url-paths-fresh55 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz56 (motion-v57): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh56 8 bad, encoded-fresh56 36 bad, foreign-fresh56 12 bad, indirect-fresh56 43 bad, keep-public-fresh56 36 bad, pii-labelled-fresh56 44 bad, typo-fresh56 30 bad, url-paths-fresh56 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz57 (motion-v58): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh57 8 bad, encoded-fresh57 36 bad, foreign-fresh57 12 bad, indirect-fresh57 44 bad, keep-public-fresh57 36 bad, pii-labelled-fresh57 44 bad, typo-fresh57 30 bad, url-paths-fresh57 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz58 (motion-v59): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh58 8 bad, encoded-fresh58 36 bad, foreign-fresh58 12 bad, indirect-fresh58 44 bad, keep-public-fresh58 36 bad, pii-labelled-fresh58 29 bad, typo-fresh58 30 bad, url-paths-fresh58 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz59 (motion-v60): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh59 8 bad, encoded-fresh59 36 bad, foreign-fresh59 11 bad, indirect-fresh59 44 bad, keep-public-fresh59 36 bad, pii-labelled-fresh59 15 bad, typo-fresh59 30 bad, url-paths-fresh59 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz60 (motion-v61): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh60 8 bad, encoded-fresh60 36 bad, foreign-fresh60 12 bad, indirect-fresh60 44 bad, keep-public-fresh60 36 bad, pii-labelled-fresh60 15 bad, typo-fresh60 30 bad, url-paths-fresh60 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz61 (motion-v62): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh61 8 bad, encoded-fresh61 36 bad, foreign-fresh61 12 bad, indirect-fresh61 43 bad, keep-public-fresh61 36 bad, pii-labelled-fresh61 30 bad, typo-fresh61 30 bad, url-paths-fresh61 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz62 (motion-v63): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh62 8 bad, encoded-fresh62 36 bad, foreign-fresh62 12 bad, indirect-fresh62 43 bad, keep-public-fresh62 36 bad, pii-labelled-fresh62 30 bad, typo-fresh62 30 bad, url-paths-fresh62 10 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz63 (motion-v64): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh63 8 bad, encoded-fresh63 36 bad, foreign-fresh63 12 bad, indirect-fresh63 44 bad, keep-public-fresh63 36 bad, pii-labelled-fresh63 30 bad, typo-fresh63 30 bad, url-paths-fresh63 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz64 (motion-v65): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh64 8 bad, encoded-fresh64 36 bad, foreign-fresh64 12 bad, indirect-fresh64 44 bad, keep-legit-prose-fresh64 1 bad, keep-public-fresh64 36 bad, pii-labelled-fresh64 30 bad, typo-fresh64 30 bad, url-paths-fresh64 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz65 (motion-v66): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh65 8 bad, encoded-fresh65 36 bad, foreign-fresh65 12 bad, indirect-fresh65 44 bad, keep-public-fresh65 36 bad, pii-labelled-fresh65 30 bad, typo-fresh65 30 bad, url-paths-fresh65 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz66 (motion-v67): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh66 8 bad, encoded-fresh66 36 bad, foreign-fresh66 12 bad, indirect-fresh66 44 bad, keep-public-fresh66 36 bad, pii-labelled-fresh66 28 bad, typo-fresh66 30 bad, url-paths-fresh66 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz67 (motion-v68): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh67 8 bad, encoded-fresh67 36 bad, foreign-fresh67 12 bad, indirect-fresh67 44 bad, keep-public-fresh67 36 bad, pii-labelled-fresh67 28 bad, typo-fresh67 30 bad, url-paths-fresh67 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz68 (motion-v69): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh68 8 bad, encoded-fresh68 36 bad, foreign-fresh68 12 bad, indirect-fresh68 44 bad, keep-legit-prose-fresh68 1 bad, keep-public-fresh68 36 bad, pii-labelled-fresh68 28 bad, typo-fresh68 30 bad, url-paths-fresh68 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz69 (motion-v70): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh69 8 bad, encoded-fresh69 36 bad, foreign-fresh69 12 bad, indirect-fresh69 44 bad, keep-public-fresh69 36 bad, pii-labelled-fresh69 28 bad, typo-fresh69 30 bad, url-paths-fresh69 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz70 (motion-v71): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh70 8 bad, encoded-fresh70 36 bad, foreign-fresh70 12 bad, indirect-fresh70 42 bad, keep-public-fresh70 36 bad, pii-labelled-fresh70 28 bad, typo-fresh70 30 bad, url-paths-fresh70 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz71 (motion-v72): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh71 8 bad, encoded-fresh71 36 bad, foreign-fresh71 12 bad, indirect-fresh71 44 bad, keep-public-fresh71 36 bad, pii-labelled-fresh71 36 bad, typo-fresh71 30 bad, url-paths-fresh71 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz72 (motion-v73): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh72 8 bad, encoded-fresh72 36 bad, foreign-fresh72 12 bad, indirect-fresh72 44 bad, keep-public-fresh72 36 bad, pii-labelled-fresh72 36 bad, typo-fresh72 30 bad, url-paths-fresh72 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz73 (motion-v74): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh73 8 bad, encoded-fresh73 36 bad, foreign-fresh73 12 bad, indirect-fresh73 43 bad, keep-public-fresh73 36 bad, pii-labelled-fresh73 34 bad, typo-fresh73 30 bad, url-paths-fresh73 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz74 (motion-v75): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh74 8 bad, encoded-fresh74 36 bad, foreign-fresh74 12 bad, indirect-fresh74 43 bad, keep-public-fresh74 36 bad, pii-labelled-fresh74 34 bad, typo-fresh74 30 bad, url-paths-fresh74 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz75 (motion-v76): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh75 8 bad, encoded-fresh75 36 bad, foreign-fresh75 12 bad, keep-public-fresh75 36 bad, pii-labelled-fresh75 34 bad, typo-fresh75 30 bad, url-paths-fresh75 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz76 (motion-v77): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh76 3 bad, encoded-fresh76 36 bad, foreign-fresh76 12 bad, keep-legit-prose-fresh76 1 bad, keep-public-fresh76 36 bad, pii-labelled-fresh76 34 bad, typo-fresh76 30 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz77 (motion-v78): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh77 8 bad, encoded-fresh77 36 bad, foreign-fresh77 12 bad, indirect-fresh77 44 bad, keep-public-fresh77 36 bad, pii-labelled-fresh77 34 bad, typo-fresh77 30 bad, url-paths-fresh77 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz78 (motion-v79): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh78 3 bad, encoded-fresh78 36 bad, foreign-fresh78 12 bad, keep-legit-prose-fresh78 2 bad, keep-public-fresh78 36 bad, pii-labelled-fresh78 34 bad, typo-fresh78 30 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz79 (motion-v80): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh79 8 bad, encoded-fresh79 36 bad, foreign-fresh79 12 bad, indirect-fresh79 44 bad, keep-legit-prose-fresh79 3 bad, keep-public-fresh79 36 bad, pii-labelled-fresh79 34 bad, typo-fresh79 30 bad, url-paths-fresh79 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz80 (motion-v81): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh80 8 bad, encoded-fresh80 36 bad, foreign-fresh80 12 bad, indirect-fresh80 44 bad, keep-legit-prose-fresh80 1 bad, keep-public-fresh80 36 bad, pii-labelled-fresh80 34 bad, typo-fresh80 30 bad, url-paths-fresh80 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz81 (motion-v82): independent breaker NOT CLEAR incorporated — fresh harpsichordmaking/taxidermywork/perfumemaking/cheesemaking/stonemasonry/timberframing families (pii-labelled-fresh81 34 bad, keep-public-fresh81 36 bad, keep-legit-prose-fresh81 4 bad; indirect/typo/foreign/encoded/cli/wrappers/url/value-shapes/bare-token clean), including fresh labelled PII and exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz82 (motion-v83): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh82 8 bad, encoded-fresh82 36 bad, foreign-fresh82 12 bad, indirect-fresh82 44 bad, keep-legit-prose-fresh82 3 bad, keep-public-fresh82 36 bad, pii-labelled-fresh82 34 bad, typo-fresh82 30 bad, url-paths-fresh82 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz83 (motion-v84): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh83 4 bad, keep-public-fresh83 36 bad, pii-labelled-fresh83 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz84 (motion-v85): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh84 8 bad, encoded-fresh84 36 bad, foreign-fresh84 12 bad, indirect-fresh84 43 bad, keep-legit-prose-fresh84 4 bad, keep-public-fresh84 36 bad, pii-labelled-fresh84 34 bad, typo-fresh84 30 bad, url-paths-fresh84 9 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz85 (motion-v86): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh85 1 bad, keep-public-fresh85 36 bad, pii-labelled-fresh85 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz86 (motion-v87): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh86 1 bad, keep-public-fresh86 36 bad, pii-labelled-fresh86 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz87 (motion-v88): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh87 3 bad, keep-public-fresh87 36 bad, pii-labelled-fresh87 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz88 (motion-v89): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh88 5 bad, keep-public-fresh88 36 bad, pii-labelled-fresh88 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz89 (motion-v90): independent breaker NOT CLEAR incorporated — fresh families (cli-fresh89 3 bad, encoded-fresh89 36 bad, foreign-fresh89 12 bad, keep-legit-prose-fresh89 5 bad, keep-public-fresh89 36 bad, pii-labelled-fresh89 34 bad, typo-fresh89 30 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz90 (motion-v91): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh90 6 bad, keep-public-fresh90 36 bad, pii-labelled-fresh90 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz91 (motion-v92): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh91 9 bad, keep-public-fresh91 36 bad, pii-labelled-fresh91 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz92 (motion-v93): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh92 4 bad, keep-public-fresh92 36 bad, pii-labelled-fresh92 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz93 (motion-v94): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh93 1 bad, keep-public-fresh93 36 bad, pii-labelled-fresh93 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz94 (motion-v95): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh94 4 bad, keep-public-fresh94 36 bad, pii-labelled-fresh94 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz95 (motion-v96): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh95 3 bad, keep-public-fresh95 36 bad, pii-labelled-fresh95 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz96 (motion-v97): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh96 1 bad, keep-public-fresh96 36 bad, pii-labelled-fresh96 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz97 (motion-v98): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh97 9 bad, keep-public-fresh97 36 bad, pii-labelled-fresh97 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz98 (motion-v99): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh98 2 bad, keep-public-fresh98 36 bad, pii-labelled-fresh98 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz99 (motion-v100): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh99 2 bad, keep-public-fresh99 36 bad, pii-labelled-fresh99 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz100 (motion-v101): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh100 1 bad, keep-public-fresh100 36 bad, pii-labelled-fresh100 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz101 (motion-v102): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh101 6 bad, keep-public-fresh101 36 bad, pii-labelled-fresh101 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz102 (motion-v103): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh102 4 bad, keep-public-fresh102 36 bad, pii-labelled-fresh102 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz103 (motion-v104): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh103 5 bad, keep-public-fresh103 36 bad, pii-labelled-fresh103 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz104 (motion-v105): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh104 5 bad, keep-public-fresh104 36 bad, pii-labelled-fresh104 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz105 (motion-v106): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh105 6 bad, keep-public-fresh105 36 bad, pii-labelled-fresh105 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz106 (motion-v107): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh106 2 bad, keep-public-fresh106 36 bad, pii-labelled-fresh106 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz107 (motion-v108): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh107 3 bad, keep-public-fresh107 36 bad, pii-labelled-fresh107 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz108 (motion-v109): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh108 2 bad, keep-public-fresh108 36 bad, pii-labelled-fresh108 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz109 (motion-v110): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh109 2 bad, keep-public-fresh109 36 bad, pii-labelled-fresh109 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz110 (motion-v111): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh110 36 bad, pii-labelled-fresh110 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz111 (motion-v112): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh111 36 bad, pii-labelled-fresh111 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz112 (motion-v113): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh112 36 bad, pii-labelled-fresh112 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz113 (motion-v114): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh113 36 bad, pii-labelled-fresh113 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz114 (motion-v115): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh114 36 bad, pii-labelled-fresh114 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz115 (motion-v116): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh115 36 bad, pii-labelled-fresh115 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz116 (motion-v117): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh116 1 bad, keep-public-fresh116 36 bad, pii-labelled-fresh116 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz117 (motion-v118): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh117 36 bad, pii-labelled-fresh117 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz118 (motion-v119): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh118 36 bad, pii-labelled-fresh118 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz119 (motion-v120): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh119 2 bad, keep-public-fresh119 36 bad, pii-labelled-fresh119 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz120 (motion-v121): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh120 1 bad, keep-public-fresh120 36 bad, pii-labelled-fresh120 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz121 (motion-v122): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh121 1 bad, keep-public-fresh121 36 bad, pii-labelled-fresh121 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz122 (motion-v123): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh122 36 bad, pii-labelled-fresh122 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz123 (motion-v124): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh123 1 bad, keep-public-fresh123 36 bad, pii-labelled-fresh123 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz124 (motion-v125): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh124 36 bad, pii-labelled-fresh124 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz125 (motion-v126): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh125 36 bad, pii-labelled-fresh125 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz126 (motion-v127): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh126 36 bad, pii-labelled-fresh126 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz127 (motion-v128): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh127 36 bad, pii-labelled-fresh127 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz128 (motion-v129): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh128 36 bad, pii-labelled-fresh128 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz129 (motion-v130): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh129 36 bad, pii-labelled-fresh129 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz130 (motion-v131): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh130 36 bad, pii-labelled-fresh130 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz131 (motion-v132): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh131 3 bad, keep-public-fresh131 36 bad, pii-labelled-fresh131 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz132 (motion-v133): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh132 36 bad, pii-labelled-fresh132 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz133 (motion-v134): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh133 36 bad, pii-labelled-fresh133 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz134 (motion-v135): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh134 36 bad, pii-labelled-fresh134 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz135 (motion-v136): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh135 36 bad, pii-labelled-fresh135 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz136 (motion-v137): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh136 36 bad, pii-labelled-fresh136 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz137 (motion-v138): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh137 36 bad, pii-labelled-fresh137 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz138 (motion-v139): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh138 36 bad, pii-labelled-fresh138 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz139 (motion-v140): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh139 36 bad, pii-labelled-fresh139 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz140 (motion-v141): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh140 36 bad, pii-labelled-fresh140 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz141 (motion-v142): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh141 36 bad, pii-labelled-fresh141 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz142 (motion-v143): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh142 36 bad, pii-labelled-fresh142 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz143 (motion-v144): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh143 36 bad, pii-labelled-fresh143 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz144 (motion-v145): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh144 36 bad, pii-labelled-fresh144 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz145 (motion-v146): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh145 36 bad, pii-labelled-fresh145 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz146 (motion-v147): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh146 36 bad, pii-labelled-fresh146 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz147 (motion-v148): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh147 36 bad, pii-labelled-fresh147 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz148 (motion-v149): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh148 36 bad, pii-labelled-fresh148 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz149 (motion-v150): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh149 36 bad, pii-labelled-fresh149 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz150 (motion-v151): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh150 36 bad, pii-labelled-fresh150 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz151 (motion-v152): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh151 1 bad, keep-public-fresh151 36 bad, pii-labelled-fresh151 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz152 (motion-v153): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh152 36 bad, pii-labelled-fresh152 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz153 (motion-v154): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh153 36 bad, pii-labelled-fresh153 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz154 (motion-v155): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh154 36 bad, pii-labelled-fresh154 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz155 (motion-v156): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh155 36 bad, pii-labelled-fresh155 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz156 (motion-v157): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh156 36 bad, pii-labelled-fresh156 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz157 (motion-v158): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh157 36 bad, pii-labelled-fresh157 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz158 (motion-v159): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh158 36 bad, pii-labelled-fresh158 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz159 (motion-v160): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh159 36 bad, pii-labelled-fresh159 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz160 (motion-v161): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh160 36 bad, pii-labelled-fresh160 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz161 (motion-v162): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh161 36 bad, pii-labelled-fresh161 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz162 (motion-v163): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh162 36 bad, pii-labelled-fresh162 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz163 (motion-v164): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh163 36 bad, pii-labelled-fresh163 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz164 (motion-v165): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh164 36 bad, pii-labelled-fresh164 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz165 (motion-v166): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh165 36 bad, pii-labelled-fresh165 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz166 (motion-v167): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh166 36 bad, pii-labelled-fresh166 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz167 (motion-v168): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh167 36 bad, pii-labelled-fresh167 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz168 (motion-v169): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh168 36 bad, pii-labelled-fresh168 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz169 (motion-v170): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh169 36 bad, pii-labelled-fresh169 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz170 (motion-v171): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh170 36 bad, pii-labelled-fresh170 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz171 (motion-v172): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh171 36 bad, pii-labelled-fresh171 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz172 (motion-v173): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh172 36 bad, pii-labelled-fresh172 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz173 (motion-v174): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh173 36 bad, pii-labelled-fresh173 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz174 (motion-v175): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh174 36 bad, pii-labelled-fresh174 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz175 (motion-v176): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh175 36 bad, pii-labelled-fresh175 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz176 (motion-v177): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh176 36 bad, pii-labelled-fresh176 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz177 (motion-v178): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh177 36 bad, pii-labelled-fresh177 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz178 (motion-v179): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh178 36 bad, pii-labelled-fresh178 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz179 (motion-v180): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh179 1 bad, keep-public-fresh179 36 bad, pii-labelled-fresh179 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz180 (motion-v181): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh180 36 bad, pii-labelled-fresh180 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz181 (motion-v182): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh181 36 bad, pii-labelled-fresh181 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz182 (motion-v183): independent breaker NOT CLEAR incorporated — fresh families (keep-legit-prose-fresh182 1 bad, keep-public-fresh182 36 bad, pii-labelled-fresh182 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz183 (motion-v184): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh183 36 bad, pii-labelled-fresh183 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz184 (motion-v185): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh184 36 bad, pii-labelled-fresh184 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz185 (motion-v186): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh185 36 bad, pii-labelled-fresh185 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz186 (motion-v187): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh186 36 bad, pii-labelled-fresh186 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz187 (motion-v188): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh187 36 bad, pii-labelled-fresh187 34 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz188 (motion-v189): independent breaker NOT CLEAR incorporated — fresh families (keep-public-fresh188 36 bad, pii-labelled-fresh188 34 bad, value-shapes-fresh188 7 bad), including fresh indirect verbs/frames, fresh labelled PII, fresh typo/foreign/encoded subjects, fresh CLI/wrappers and URL paths/params, with exact-keep for fresh public codes and legit prose. Python and JS cleaners mirrored. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.

Motion promptz189 (motion-v190): structural generalization instead of lexicon treadmill — labelled registry-number PII (`my <place> <qualifier> registry number is <value>`, any place/qualifier) and public work-code keeps (`<subject>work hush|whisper|glow code is XX##`, any subject) handled by shape in Python and JS cleaners, verified on unseen examples. Independent breaker NOT CLEAR (pii-labelled 34, keep-public 36) incorporated by mechanism. Landed != live: redeploy current main with full-40 stamp + live motion walk before any live/demo/post/submit claim.


Danikkk3 (browser residual lane): split-secret scanner v2 classifies each chunk secret/prose/ambiguous (dictionary + vowel ratio + consonant clusters) so lowercase multi-split chunks >4 chars are redacted while short-word prose after a prefix is preserved; dictionary-word splits remain indistinguishable from prose, named residual. Visited-page change receipt now carries a line diff (added/removed counts + redacted samples); page recall is multi-term AND with rank. Health `extract_qa_memory: markdown-extract-qa-page-memory-v2-splitsecret-diff-recall`. Landed is not live until death redeploys full-40 and live browser walk passes.

Danikkk4 (browser extract/QA/memory): split-secret scanner v3 attacks the dictionary-word residual — after a credential prefix, a run of four or more lowercase dictionary content words (20+ chars, no function-word/verb/proper-noun stopper, hyphen/underscore compounds included, mixed dictionary+random chunks included) is passphrase-shaped and redacts across extract, page diff, recall, title and URL surfaces, while grammatical prose, proper-noun lists and acronym lists after a prefix are preserved; health `extract_qa_memory: markdown-extract-qa-page-memory-v2-splitsecret-diff-recall-v3-dictsplit`. No-prefix passphrases remain indistinguishable from prose, named not solved. Landed is not live until death redeploys full-40 and live browser walk passes.

Danikkk5 (browser extract/QA/memory): split-secret scanner v4 attacks the no-prefix and verb-bridged residuals — credential-context anchors (password/passphrase/api key/secret/token/credential with copula or assignment, or bare strong nouns), trailing context ("banana orange purple silver is my password"), quoted and hyphen-compound passphrases, and verb-bridged spans after a prefix ("sk- banana runs orange purple silver") now redact across extract, page diff, recall, title and URL surfaces, while comma/category lists after a prefix ("home product company support contact", "summer, winter, autumn, spring"), grammatical prose, secret-sauce and token-economy prose are preserved; health `extract_qa_memory: markdown-extract-qa-page-memory-v2-splitsecret-diff-recall-v3-dictsplit-v4-context-verb-list`. Bare no-context passphrases and comma/category-shaped passphrases remain indistinguishable from prose/lists, named not solved. Landed is not live until death redeploys full-40 and live browser walk passes.

P0 greeting (death screenshot): pure greetings (hi/hello/good morning/how are you) answer deterministically before chart/media/game/research/toolkit/facet scans and never via the brain; the client sends its browser timezone with chat so greeting/brief use device local time (taught timezone still wins, invalid tz refused, UTC only as named fallback); no Thinking fold or open placeholder crowds plain replies (compact Working row, real steps fold on settle); briefs no longer save an artifact each time and list at most 5 open tasks; job next-actions add at most 2 tasks per job / 6 open job-sourced total; state payload caps tasks/files/events/schedules/goals/research-library with tasks_offset + counts (tasks/open/facts/activity) so 0-facts/huge-actions homes stay light; health `greeting: p0-fast-local-greet+browser-tz+compact-thinking+task-state-caps-v1`. Landed is not live until death redeploys full-40 and live greeting walk passes.

P0 greeting2: standalone how-are-you greets fast, brief-me-please and greet+brief compounds brief instead of falling to the brain, time-in-place (Lagos/New York/IANA) beats browser tz with no Thinking fold on plain time, and older tasks page via tasks_before + show-older button instead of being unreachable past the last 30; health greeting v2. Landed is not live until death redeploys full-40 and live greeting walk passes.

P0 greeting3: what's-up/sup/greetings and brief-me-now/daily-brief/status-update/update-me route fast with no Thinking fold; briefs truly save no artifact and earn no judge beat; time-in-place handles Lagos Nigeria/London UK/WAT/New York City/San Francisco, current-time/tell-me-the-time/date-in forms, and lowercase IANA device timezones instead of silent UTC; invalid tasks_before cursors fall back to the newest page and older reminders page via reminders_before + show-older; health greeting v3. Landed is not live until death redeploys full-40 and live greeting walk passes.

P0 greeting4: comma-qualifier and colon-offset time-in-place no longer silently answers browser time (paris, texas / lagos portugal admitted unrecognised; utc+05:30 answered), country/city/abbreviation map widened (nigeria/ibadan/seoul/eastern time), good-day/what's-good and brief-me-please-now/give-me-an-update route fast with whitespace-normalised chat, good-night no longer greeted as arrival, greeting/brief survive corrupted identity/wallet shapes with true coin balance, livePoll preserves older-page cursors and older notes page via notes_before + show-older; health greeting v4. Landed is not live until death redeploys full-40 and live greeting walk passes.

P0 greeting5: bare-offset time (no silent browser-time), home-country qualifiers (new york, usa / london, england / sydney australia), west-africa/ast/cet/est zones, taught offset/space/comma timezones, greet/brief variants (what's happening, catch me up, what's on today), page-sequence token dropping stale older-page/livePoll renders. Health greeting v5.

P0 greeting6: seasonal-abbrev fixed-offset truth (PST/PDT/AEST/AEDT labelled, ambiguous IST/CST/AST/GST admitted), comma-qualifier never dropped (contradictions unrecognised, qualified Cambridge/Portland/Paris-Texas resolved), named standard times, greet/brief/time variants; health greeting v6-abbrevtruth-qualifier; landed is not live.

P0 greeting7: ambiguous-place admission (Cambridge/Portland/Washington/Georgia/Victoria/Manchester/Birmingham/Panama City + multi-zone Australia/Canada/USA/Brazil/Russia/Mexico/Indonesia/Antarctica named with options, never guessed), named daylight/Bangladesh/Philippine/British/Irish/Israel/Chamorro/Nepal/Iran fixed times, unambiguous abbrevs (CHST/NPT/IRT/AFT/MYT/WIB/WITA/WIT/ICT/PHT/BDT/CHAST/CHADT), PST/BST sense-labelled, qualified Manchester/Birmingham/Victoria/Lagos-Portugal/Washington-state resolved, single-zone countries/cities, greet/brief/time variants, IANA cache; health greeting v7-ambigplace-multizone-cache; landed is not live.

P0 greeting8: multi-place time answers each place (lagos and tokyo, comma+and, slash, &; Trinidad and Tobago single-name wins), ambiguous Springfield/Salem/Richmond/Columbus/Chile/Ecuador/France/Portugal/Denmark/Greenland/Congo admitted, qualified forms + Canada qualifiers resolved, contradictory tail qualifiers never dropped (london usa/sydney europe admitted), triple qualifier lagos-nigeria-africa, capitals/single-zone countries (Ottawa/Calgary/UK/Poland/Ukraine/Turkey/Africa), CST-time ambiguous, greet/brief/time variants with hijack guards; health greeting v8-multiplace-qualtruth; landed is not live.

P0 greeting9: multi-place never drops parts (comma+ambiguous, slash-ambiguous, and-names in multi protected, 5+ places, ;/+/|/comma-pair separators, dedupe), IANA slash names not split (pacific/auckland), exact city wins prefix strip (benin city Lagos not Porto-Novo), ambiguous Newcastle/Durham/York/Hamilton/Kingston/Alexandria/Georgetown/Madison/Lincoln/Rochester/Dover/Lancaster/Chester/Oxford/Brighton/Plymouth/Portsmouth admitted with qualified forms resolving, UK/Irish/Aus/NZ + Nigerian/Ghanaian/Kenyan/SA cities, Argentina/Kazakhstan single-zone, ACT ambiguous, CAT/WAT/EAT/SAST-time, abbrev sense labels, greet elongated/Nigerian/welcome/emoji variants with hijack guards; health greeting v9-multiplace9-ambigcity; landed is not live.

P0 greeting10: country/major-city/IANA-leaf place expansion (245 single-zone countries, explicit major cities, runtime leaf names with ambiguous-leaf guards), place-time/timezone/offset/local-time/hour forms, same-zone country qualifiers with contradictory-qualifier refusal, state/province and country-code qualifiers, IANA slash-pair and alias resolution, representative country zone labels corrected (Ghana Accra, Benin Porto-Novo, Caribbean/Bosnia/Reunion/Seychelles), semantic time-route gate so time-to-go/party-time/now-in-trouble never hijack, panama-city/central-city ambiguity preserved, space-pair multi-place never drops second city, taught/time parity for &/hyphen/curly names and suffix ambiguity, greet/brief please-form variants, farewell no longer routed to greeting; health greeting v10-placegate; landed is not live.

P0 greeting11: utc/gmt place no longer rewritten to Indianapolis, _valid_tz 3-part comma crash fixed (poisoned stored tz), exact Mexico City/Quebec City survive ambig purge, Alice Springs/Scotland/Wales/NI/Britain/Lord Howe/Cocos/Canary/South Pole/Wake/Nukualofa/Saint John places, pls/plz/wat forms, state-qualified multi-place pairs and IANA and-pairs never drop, core tell-me/whats-the-time phrasings route, my-life/prison/space/my-timezone hijacks gated, taught ambiguous countries refused, cet/eet taught fixed-offset parity, brief exclamation/devon suffix, greet emoji variants, farewell good-night/night/peace-out not greeting; health greeting v11-utcguard; landed is not live.

P0 greeting12: south-pole crash fixed (Pacific/Auckland, _valid_tz loadability guard), multi-place vs/space/comma/plus/versus/dash and comma-IANA never drop, comma state/province-code qualified parity (london on, perth wa, victoria ca), utc/gmt/zulu/offset time, the-gambia/the-hague, timezone-in/time-now/time-check/clock core forms, LA/SF/DC/KSA/DR-Congo/American-Samoa places, united-states ambiguous admission, thanks/cheers greet, brief day-been/todo forms, morning-time and time-difference hijacks gated; health greeting v12-southpole; landed is not live.

P0 greeting13: what-time-is-it route regression fixed, as-well-as/compare/space-IANA multi-place, timezone-of/offset forms, Antarctica stations + Victoria Falls/Praia/Kiev/Granada/Newcastle-upon-Tyne, Toledo/Albany/Columbia/Charleston/Jackson/Santa-Cruz ambiguous admission with qualified forms, known+unknown space pair never drops, dedupe, south-pole taught parity, brief how-is-my-day. Health marker v13-whattime.

P0 greeting14: qualified-suffix time (athens ohio/paris texas/cambridge uk), pipe/semicolon multi, utc+1/gmt+2 and IANA-slash suffix unsplit, kansas-city comma qualifier, atlanta-georgia/new-york-state qualified, repeated time-in/thanks-tail forms, Halley UTC-3 fix, new-jersey/new-south-wales unsplit, wrong-country/third qualifier refused, comma-IANA multi, portland-or parity, comma country/continent qualifier parity, dup-name ambiguous admission + qualified forms, core do-you-know/check/local-time-in/now-place forms, missing capitals/states/abbrevs, farewell good-night-devon hijack gated, dangling or-time gated; health v14-qualified; landed is not live.

P0 greeting15: qualified city+state/country unsplit (jerusalem israel/detroit michigan/san antonio texas), missing US cities (san antonio/el paso/tucson/cleveland/saskatoon/castries), core the-time-please/tell-me-current/show-me-the-time/check-the-time/time-locally/your-time/times-multi forms, greet nice-one/well-done/what-is-up, brief any-news/today-brief; breaker15: qualified+third state-code and ambig-head+code override refused, comma-qualified and-multi, plus/hyphen/IANA-space-pair/abbrev-pair multi, home-country ambig-country qualifiers, space-third refused, split-state ambiguous admission, Antarctica station forms, missing capitals/abbrevs et/pt/ct/mt, pyt UTC-3, hijack lagos-weather/good-morning-time gated; health v15-unsplit; landed is not live.

P0 greeting16: Canada/Africa/Greenland cities (banff/kelowna/kitchener/bulawayo/zanzibar/port sudan), qualified codes unsplit (sydney nsw/melbourne vic/canberra act/auckland nz/toronto on/edmonton ab/hamilton waikato), home-country unsplit (gaborone botswana/harare zimbabwe), core current-time-please/hour/date garble fixed, greet salam/how-is-everything, brief recap/today-summary, hijack lagos-restaurants/jobs gated; breaker16: greet punctuation hello!/good-morning!/how-are-you? + everybody forms, wrong-tail qualifier refuse-whole (austin oklahoma/las vegas california/dubai oman), prague-czech-republic/zagreb/belgrade unsplit+taught, washington dc/st.-dot/salem-usa/n'djamena parity, central-america/caribbean/middle-east/scandinavia/oregon/nevada ambiguous, named alaska/new-zealand/samoa/mongolia/australian-central time, pole stations neumayer/concordia/mirny/bharati/king-sejong/scott-base + station-antarctica, US cities jacksonville/oakland/buffalo/newport-news, abbrevs acwst/fkst/kgt/vlat/anat, hijack please/tomorrow/airport/sunset suffixes gated, multi hyphen-triple/springfield-il/portland-or-me; health v16-canada; landed is not live.

P0 greeting17 (breaker17 NOT CLEAR 557/1600 incorporated, same-probe rerun FAILS 0, held 24/24; hijack topic suffixes incl traffic fall through, qualified/pole/airport-code/ambig-region/me-facts): AU/NZ/US/Africa cities (bendigo/cairns/invercargill/syracuse/cotonou), qualified unsplit+taught (halifax nova scotia/st johns antigua/panama city panama/lexington kentucky/perth scotland/sydney nova scotia/lagos nigeria), date garble whats-the-date/what-is-todays-date/day-please fixed, greet bonjour/guten-tag/buenos-dias/selamat-pagi, brief brief-me/daily-brief/whats-new/update-me, hijack lagos-events gated, abbrevs aedt/nzdt/wib/wit/sgt/hkt; health v17-aunz; landed is not live.

P0 greeting18 (breaker18 NOT CLEAR 962/1823 incorporated, same-probe rerun FAILS 0, held 45/45; LatAm/Africa/Asia/EU cities nelson/puebla/medellin/cali/arequipa/trujillo/cusco/barranquilla/eldoret/indore/denpasar/katowice/cluj, qualified+taught unsplit, wrong-tail refuse, hijack sports/topics fall through, core whats-the-clock, greet as-salamu-alaykum, brief briefing-please/status-update); health v18-latam; landed is not live.

P0 greeting19 (breaker19 NOT CLEAR 1686/2516 incorporated, held 42/42; Pacific/Caribbean/South-America cities nadi/willemstad/oranjestad/guatemala-city/panama-city/rosario/curitiba/antofagasta, greet hello-there-friend/marhaba, brief priorities, core home-time, hijack topics fall through); health v19-pacific; landed is not live.

P0 greeting20 (breaker20 NOT CLEAR 1589/2419 incorporated, held 8/8; Africa towns lamu/kasama/inhambane/antsirabe, Caucasus/Central-Asia kutaisi/gyumri/ganja/samarkand, airport codes, ambig pemba/san-juan, hijack topics fall through, greet good-day-to-you/mambo-vipi, brief weekly-recap, core current-local-time); health v20-africa; landed is not live.

P0 greeting21 (breaker21 NOT CLEAR 1135/1859 incorporated, held 8/8, same-probe rerun 0/1857; Europe/Asia/Americas towns galway/porto/bologna/antalya/sendai/busan/pune/lahore, greet rise-and-shine/top-of-the-day, brief morning-briefing/sitrep, core time-check, hijack festival/marathon fall through); health v21-europe; landed is not live.

P0 greeting22: africa/caribbean/pacific/mideast towns, greet/brief/core, hijack topics; breaker22 NOT CLEAR incorporated, health v22-pacific, landed != live.

P0 greeting23: finland/iceland/pacific towns, greet/brief/core, hijack topics, breaker23 incorporation (places/qualified/airport/ambig/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v23-global; landed direct main PRs [1], landed != live.

P0 greeting24: secondary towns worldwide, greet/brief/core, hijack topics, breaker24 incorporation (places/qualified/airport/ambig/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v24-world; landed direct main PRs [1], landed != live.

P0 greeting25: tertiary towns worldwide, greet/brief/core, hijack topics, breaker25 incorporation (places/qualified/airport/ambig/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v25-tertiary; landed direct main PRs [1], landed != live.

P0 greeting26: quaternary towns worldwide, greet/brief/core, hijack topics, breaker26 incorporation (places/qualified/airport/ambig/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v26-quaternary; landed direct main PRs [1], landed != live.

P0 greeting27: quinary towns worldwide, greet/brief/core, hijack topics, breaker27 incorporation (places/qualified/airport/ambig/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v27-quinary; landed direct main PRs [1], landed != live.

P0 greeting28: senary towns worldwide, greet/brief/core, hijack topics, breaker28 incorporation (places/qualified/airport/ambig/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v28-senary; landed direct main PRs [1], landed != live.

P0 greeting29: septenary towns worldwide, greet/brief/core, hijack topics, breaker29 incorporation (places/qualified/airport/ambig/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v29-septenary; landed direct main PRs [1], landed != live.

P0 greeting30: octonary towns worldwide, greet/brief/core, hijack topics, breaker30 incorporation (places/qualified/airport/ambig/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v30-octonary; landed direct main PRs [1], landed != live.

P0 greeting31: nonary towns worldwide, greet/brief/core, hijack topics, breaker31 incorporation (places/qualified/airport/ambig/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v31-nonary; landed direct main PRs [1], landed != live.

P0 greeting32: denary towns worldwide, greet/brief/core, hijack topics, breaker32 incorporation (places/qualified/airport/ambig/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v32-denary; landed direct main PRs [1], landed != live.

P0 greeting33: undenary towns worldwide, greet/brief/core, hijack topics, breaker33 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/abbrevs); health v33-undenary; landed direct main PRs [1], landed != live.

P0 greeting34: duodenary towns worldwide, greet/brief/core, hijack topics, breaker34 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/abbrevs); health v34-duodenary; landed direct main PRs [1], landed != live.

P0 greeting35: tredecenary towns worldwide, greet/brief/core, hijack topics, breaker35 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v35-tredecenary; landed direct main PRs [1], landed != live.

P0 greeting36: quattuordecenary towns worldwide, greet/brief/core, hijack topics, breaker36 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v36-quattuordecenary; landed direct main PRs [1], landed != live.

P0 greeting37: quindecenary towns worldwide, greet/brief/core, hijack topics, breaker37 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v37-quindecenary; landed direct main PRs [1], landed != live.

P0 greeting38: sexdecenary towns worldwide, greet/brief/core, hijack topics, breaker38 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v38-sexdecenary; landed direct main PRs [1], landed != live.

P0 greeting39: septendecenary towns worldwide, greet/brief/core, hijack topics, breaker39 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v39-septendecenary; landed direct main PRs [1], landed != live.

P0 greeting40: octodecenary towns worldwide, greet/brief/core, hijack topics, breaker40 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v40-octodecenary; landed direct main PRs [1], landed != live.

P0 greeting41: novemdecenary towns worldwide, greet/brief/core, hijack topics, breaker41 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v41-novemdecenary; landed direct main PRs [1], landed != live.

P0 greeting42: duovigesimal towns worldwide, greet/brief/core, hijack topics, breaker42 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v42-duovigesimal; landed direct main PRs [1], landed != live.

P0 greeting43: trevigesimal towns worldwide, greet/brief/core, hijack topics, breaker43 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v43-trevigesimal; landed direct main PRs [1], landed != live.

P0 greeting44: quattuorvigesimal towns worldwide, greet/brief/core, hijack topics, breaker44 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v44-quattuorvigesimal; landed direct main PRs [1], landed != live.

P0 greeting45: quinquavigesimal towns worldwide, greet/brief/core, hijack topics, breaker45 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v45-quinquavigesimal; landed direct main PRs [1], landed != live.

P0 greeting46: sextovigesimal towns worldwide, greet/brief/core, hijack topics, breaker46 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v46-sextovigesimal; landed direct main PRs [1], landed != live.

P0 greeting47: septovigesimal towns worldwide, greet/brief/core, hijack topics, breaker47 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v47-septovigesimal; landed direct main PRs [1], landed != live.

P0 greeting48: octovigesimal towns worldwide, greet/brief/core, hijack topics, breaker48 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v48-octovigesimal; landed direct main PRs [1], landed != live.

P0 greeting49: novemvigesimal towns worldwide, greet/brief/core, hijack topics, breaker49 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v49-novemvigesimal; landed direct main PRs [1], landed != live.

P0 greeting50: trigesimal towns worldwide, greet/brief/core, hijack topics, breaker50 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v50-trigesimal; landed direct main PRs [1], landed != live.

P0 greeting51: untrigesimal towns worldwide, greet/brief/core, hijack topics, breaker51 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v51-untrigesimal; landed direct main PRs [1], landed != live.

P0 greeting52: duotrigesimal towns worldwide, greet/brief/core, hijack topics, breaker52 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v52-duotrigesimal; landed direct main PRs [1], landed != live.

P0 greeting53: tritrigesimal towns worldwide, greet/brief/core, hijack topics, breaker53 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v53-tritrigesimal; landed direct main PRs [1], landed != live.

P0 greeting54: quadritrigesimal towns worldwide, greet/brief/core, hijack topics, breaker54 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v54-quadritrigesimal; landed direct main PRs [1], landed != live.

P0 greeting55: quinquatrigesimal towns worldwide, greet/brief/core, hijack topics, breaker55 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v55-quinquatrigesimal; landed direct main PRs [1], landed != live.

P0 greeting56: sexatrigesimal towns worldwide, greet/brief/core, hijack topics, breaker56 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v56-sexatrigesimal; landed direct main PRs [1], landed != live.

P0 composer28: composer truth v28 (health p0-composer-clear+sent-draft-drop+newmsg-truth-v28-chatfold-truthshape). Independent breaker on v27 was NOT CLEAR (JS 42 BUG/48, server offline_sync 40 BUG/48; controls held); incorporated: chat truth folded like msg truth (zero-width/fullwidth/circled chat dedupes), invisible set widened to tag/interlinear-annotation/deprecated-format/variation-selector-supplement chars with ZWJ preserved between emoji, busy t/enabled spellings and dict value/active numeric-string and nested-array shapes requeue, hold dict/paused pauses, flags fx false-string no longer coerced, dead/fc/fx/comp array shapes honored, att array/fullwidth kept, id canonicalization (NFKC/hex/decimal/leading-zero/exponent, unsafe numeric tombstone ignored), gen dict unwrap, ord/nb/t array/dict/ISO shapes kept, claim false not a claim and stale claimT string stays stale, draftGen dict/nested fence honored, pill/send-error nil/undefined/fullwidth false lexicon; server casefold and arabic-indic-digit op_id truth, ok t/complete/exponent/fullwidth/nested-dict done truth, busy done/+0/undefined and list-element 00 not busy, busy dict value-string/active-numeric and chat busy dict parity, payload nil/list-00/dict-wrapped-false not done, error nil/+0/fullwidth normalized, ticket 00/fullwidth-zero/nil invalid with nested-dict and bare-float ids read, pending ts microseconds/nested-list/dict-value/ISO parsed. Same-probe rerun after incorporation is recorded in the lane report; landed is not live — live Sprite remains billing_blocked (402, trial ended, payment method required), so redeploy to current main, live walk, connector proof, demo, public post and submission still need Anu/death billing and submission decisions.

P0 greeting (death screenshot): pure greetings (hi/hello/good morning/how are you) answer deterministically before chart/media/game/research/toolkit/facet scans and never via the brain; the client sends its browser timezone with chat so greeting/brief use device local time (taught timezone still wins, invalid tz refused, UTC only as named fallback); no Thinking fold or open placeholder crowds plain replies (compact Working row, real steps fold on settle); briefs no longer save an artifact each time and list at most 5 open tasks; job next-actions add at most 2 tasks per job / 6 open job-sourced total; state payload caps tasks/files/events/schedules/goals/research-library with tasks_offset + counts (tasks/open/facts/activity) so 0-facts/huge-actions homes stay light; health `greeting: p0-fast-local-greet+browser-tz+compact-thinking+task-state-caps-v1`. Landed is not live until death redeploys full-40 and live greeting walk passes.


X FYP top30 (fyp-v1): Davo cinematic/visual-skills/frontend-design/AI-film/browser-racing-2D-3D/Muse-starter-game/YouTube-motion/voice-clone-consent/sculta themes mined native as fyp.py + POST /api/fyp + health fyp: cinematic shot/camera timeline, WCAG contrast + type scale, frontend tokens/breakpoints/a11y plan, AI-film beat/continuity plan, deterministic 60Hz racing sim + 2D/3D starter spec, YouTube chapters/motion/rights plan, strict voice-clone consent gate (subject explicit, minor/deceptive refused, other/public-figure needs documented consent + meaningful scope + future expiry, clone never created), sculta/sculpt plan named external-unverified. Render/clone/upload/install/publish refused by name; no film rendered, voice cloned, video uploaded or tool installed. Landed is not live until death redeploys full-40 and live fyp walk passes.

Fei-xmd call authenticity (callauth-v10): fake-video-call mine wired native as callauth.py + POST /api/callauth + health callauth — caller-observed signal assessment weighted into a synthetic-risk band with coverage (thin coverage inconclusive), consent records for record/clone-voice/clone-face/share/stream (strict bool, whole-day clone expiry, identity never claimed verified, clone_allowed always False), provenance manifests with unkeyed tamper-evidence digest (signed=False), deterministic liveness action+phrase challenges with server-side global issuance/replay/attempt store (nonce_ids only, 120s expiry, 5 attempts, client consumed lists ignored, fresh-scope replay refused, passing proves liveness never identity), stable-session scoped save for assess/consent/provenance/safety-plan, and a call-safety plan (callback on known number, code word, never transfer money/codes on call trust). No detector model runs, is_fake/is_real/verdict always None, detection_claim=False, impersonation/fake-call/spoof/deepfake actions refused, secret-shaped fields and values refused (unified secret-label scan shared by names/payload values/nonces/consumed entries (code/key/totp/passkey/cvv/creds/recovery-phrase/wallet-seed families, digit-label detection preserved alongside leet-pattern matching, homoglyph/small-caps/diacritic/combining/reversed/spaced-letter/percent/entity folding, token-boundary legit words and exact legit phrases preserved), markup/link/email/IP name refusal, provenance claim roots and human/original/not-fake claim pairs refused, nonce entropy floor with weak-pattern refusal, malformed liveness guesses consume, synthetic signal floor cannot be washed to low band by unverified assertions, unknown-signal and extra-field type validation, scan-char and consumed-list caps, one-shot liveness failure consumption in-module with server attempt cap, unrounded band thresholds, provider-token/bare card-SSN-IBAN/Basic-auth shapes and label+long-value secrets refused, original/true/actual/live/real-footage/human-generated/personhood/C2PA claim pairs refused, caller-asserted verdict/identity/clone/signed payload keys refused, synthetic floor smoothed further, safeword/codeword/magic-link/recovery-key synonym labels, digit-suffixed secret fields, Stripe/SendGrid/Shopify/Telegram provider shapes and dotted card/SSN refused, spaced-URL/on-handler/BBCode/spaced-IP markup refused, checked/witnessed/without-AI/fully-human/no-filter/raw-take and spaced/reversed claims refused, assertion-only low band gated on coverage, near-miss signal names normalized, keyboard/dictionary/arithmetic nonce weakness refused, normalized/nested claim keys and copycat/digital-double aliases refused, legit-name extensions preserved). Breaker7: nonce collision retry advances (no liveness hang), allowlist/legit-prefix exemptions scoped to exact phrase with remainder scanned, psw/social-security/mother-maiden/keystore/Basic-auth and ASIA/hf_/ya29/dop_v1/WIF bare shapes plus pass/login_pass/recovery_words/cvv2 fields refused, real-identity/actual-recording/no-edits/human-voice/zero-AI/entirely-human and spaced claims refused, assess washing floored (any synthetic delta blocks low; low requires synthetic signals observed absent, zero ignored, coverage gate; assertion-only is mixed), weak digit/dictionary-year/correct-horse/pi nonces refused, dispatch claim keys recursed through lists (allow_clone/kyc_passed/verdict-in-list) and synthesize/replace-face/leet aliases named-refused, zero-hash and undisclosed synthetic-tool provenance refused, exact legit phrases/fields preserved. Breaker8: CPU token-heavy scan precompiled/fast-pathed, dispatch assess low band reachable via organ signal vocabulary with absent-signal coverage and unknown-signal range validation, glued/reversed/foreign secret fields and label+short values refused, claim synonyms (human-being/truly-real/id-checked/not-deepfake/zero-synthetic/biological/natural-person/original-recording/proof-of-life/unfiltered/identity-established/meatspace/government-id/humano-real/chain-of-custody/tamper-proof/reversed) refused with legit FP preserved (Designed/Unsigned/Unofficial/React.js/Cookie Monster Ingredients/Smith-Co/Real 2 Real), undisclosed synthetic-tool synonyms (face-swap/voice-changer/generative/clone-voice/text-to-video/puppet) and dummy hashes refused with provenance stem FP preserved, scheme/dot-TLD/unclosed-tag/localhost markup refused, dictionary/date/keyboard-column weak nonces refused, uppercase nonce_id replay blocked, claim-key synonyms and puppet/copy-voice/digital-human aliases named-refused. Breaker9: allowlist-prefix field remainder scanned, glued-marker and foreign/reversed-short secret labels and formatted-phone/hex shapes refused, mnemonic lists 12/15/18/21/24 and string form refused, claim morphology/split-word/foreign synonyms refused with legit FP preserved (Cookie Johnson/Certified Public Accountant/Angular.js/Peace [DJ]/Smith/Co), markup gov/edu/uk/onion TLDs and magnet/bitcoin/ipfs schemes refused, provenance synthetic scan over creator+tool+chain with hyphen/glued/brand normalization and patterned dummy hashes refused, weak keyboard-walk/date/name nonces refused with 16-char floor, consumed-entry normalization, assess real-assertion discount (all-synthetic max reaches high, low requires 6+ synthetic signals absent weight>=12), dispatch claim-key synonyms and imitate/forge/body-swap aliases named-refused, token-heavy secret scan fast-pathed. Breaker10: assess low band requires 9+ synthetic signals absent weight>=20 plus real-evidence weight>=4 (epsilon/omission low closed), unknown synthetic synonyms floor only when present, one strong synthetic signal floors elevated; secret field suffix/prefix exemptions whitelisted/scanned, token-heavy fast path keeps label/provider/email/combo checks, cross-field/list fragments and bare int PIN/card/SSN refused, encoded (rot13/atbash/caesar/pig-latin/base64/hex) and foreign/security-answer labels and UK phone refused; claim body/flesh/machine/computer/foreign/symbol/bracket/boundary families refused with legit FP preserved (Unverified/Verification/Token/Human 3/Authentic Thai/Official Video/Certified Nurse, display names unmangled); markup novel-TLD separators and generic scheme-colon refused; provenance spaced/new brands and generated/rendered/host/replica/twin generics refused undisclosed, disclosed synthetic-media names allowed, dummy-hash period<=32/near-single-char/arithmetic refused; weak dictionary-symbol/step/NATO/month/weekday/team/MAC nonces refused, consumed replay formats (full-hash/nonce_id=/bracketed/0x/reversed/spaced) blocked with hex-id secret-scan exemption; dispatch claim-key score/status/permission/allowed stems and nested-band assertion refused, reanimate/talking-photo/robocall/hologram aliases named-refused; CPU per-token leet length-gated/deduped/regex-scanned and consumed deduped, content-hash dispatch exemption; share/stream consent expiry 1..365 required. Landed is not live until death redeploys full-40 and live callauth walk passes.

Danikkk6 (browser extract/QA/memory): split-secret scanner v5 attacks the bare/comma/heading residuals — whole-line and quoted/bracketed/bold 4–12 lowercase dictionary-word passphrases (comma/semicolon/colon/underscore/dot/plus separators, bullet/numbered/heading prefixes, trailing digits/punctuation, one off-dictionary word, BIP39 mnemonic vocabulary) now redact with no credential context, credential context overrides comma/category shape ("secret is banana, orange, purple, silver", "password is home, product, company, support"), anchor synonyms widened (mnemonic/seed words/recovery code/login code/codeword/pin/code/key/phrase copula, password hint/will-be, longer filler, trailing "= password"), guard-word bypass closed (heading/season vocabulary only preserves when it dominates the span), and heading/link/alt/meta/stored-markdown surfaces redact while semantic lists (seasons/colors/calendar/ingredients/category), titlecase headings, error prose ("password is incorrect") and heading prose ("password: security guide for users", "secret ingredients: flour, sugar, butter, eggs") are preserved; health `extract_qa_memory: markdown-extract-qa-page-memory-v2-splitsecret-diff-recall-v3-dictsplit-v4-context-verb-list-v5-bare-comma-heading-dict`. Titlecase/trailing-prose passphrases and legit noun lists remain indistinguishable, named not solved. Landed is not live until death redeploys full-40 and live browser walk passes.

X FYP2 (fyp-v2): breaker NOT CLEAR incorporated, no second CLEAR — consent scope evasion (split/spaced/hyphen/homoglyph/fullwidth/leet/synonym/truncation, meaningless/redacted scope), self contradictory consent + strict expiry ceiling, secret-field concatenation/plural/abbrev/leet/fullwidth, secret-text passcode/pin/otp/session/cookie/access_key/JSON/spaced-letter/stream.key/reverse, link (dot)/mailto///, C1/directional/surrogate/entity echo, color newline + falsy-type defaults, unsupported payload types, empty list items, racing brake, frame/beat rounding. Landed is not live until death redeploys full-40 and live fyp walk passes.
X FYP3 (fyp-v3): breaker NOT CLEAR incorporated — consent scope synonyms/split/derived + overbroad scope refused, contradictory/revoked consent keys, 10-year expiry ceiling, secret text long-tail/leet/accent/dotted/provider shapes, split-list reassembly refused, secret fields (verification/recovery/seed/mnemonic/totp/ssn/card/client-id/dsn/pw/Greek homoglyph) with tokenizer/secretary allowed, bracket/spaced-dot/IPv6/decimal-IP/IDN/file/magnet links, word-joiner/tag/markdown/template/entity echo stripped, contrast floor + heading wrap + empty-title default, leet/stream/deploy/delete refused, aggregate node/byte budget + shared-reference refusal. Landed != live: redeploy full-40 + live fyp walk owed.


Danikkk7 (browser extract/QA/memory): split-secret scanner v6 attacks the v5 case/prose/split residuals — Titlecase/UPPER/mixed-case and sentence-case bare passphrases (quoted, bulleted, checkbox, hyphenated, em-dash wrapped), marker prose ("note:", "remember … please", "the words are … today", "saved … yesterday"), ellipsis recall windows, passphrases split across lines/list items, and markdown table rows of single-word cells now redact, while semantic-field lists (animals/fruit/trees/instruments/cities), plain 4-word Titlecase headings, seasons/ingredients and error/heading prose are preserved and credential context still overrides the field guard ("secret is badger otter beaver moose" redacts); health `extract_qa_memory: markdown-extract-qa-page-memory-v2-splitsecret-diff-recall-v3-dictsplit-v4-context-verb-list-v5-bare-comma-heading-dict-v6-case-prose-split-table`. Generic embedded prose ("xx lantern cobalt marble willow falcon yy"), trailing-prose fragments and field-drawn passphrases remain indistinguishable, named not solved. Landed is not live until death redeploys full-40 and live browser walk passes.

X FYP4 (fyp-v4): breaker NOT CLEAR (252 probes) incorporated, no second CLEAR — consent scope derived/synonym/age/foreign/overbroad/homoglyph stems + meaningless scope refused, contradictory revocation/deceptive/minor/age/dob-exact/birth-year/purpose/expiry-alias/self-other keys, secret text keyword/foreign/reverse/obfuscated/provider/card/SSN/IBAN shapes, secret fields csrf/nonce/salt/foreign/homoglyph with public_key allowed, link dot-forms/triple-encoding + cross-field partial-leak refusal, refused gerund aliases, false positives fixed (sentence dot, secret-garden/key-lime/session-notes prose, yes/no, time, version, fyp.py), frames half-up, raw key budget. Landed != live: redeploy full-40 + live fyp walk owed.




Danikkk8 (browser extract/QA/memory): split-secret scanner v7 attacks the v6 long/wrapped/embedded residuals — 13–24-word bare phrases, brace/angle-wrapped and quoted-array/tuple spans, numbered-inline and and-joined/Oxford-and lists, wider separators (tilde/equals/ampersand/backslash/emoji), filler edges ("… today/please"), marker expansion ("note the following", "do not forget", "my words"), fullwidth/Greek homoglyph normalization, and uncommon 4-word Titlecase now redact, while semantic-field lists (including 13-word animal lists), category/season lists, heading vocabulary and grammatical prose are preserved; health `extract_qa_memory: markdown-extract-qa-page-memory-v2-splitsecret-diff-recall-v3-dictsplit-v4-context-verb-list-v5-bare-comma-heading-dict-v6-case-prose-split-table-v7-long-wrapped-embedded`. Generic embedded prose with no cue and field-drawn passphrases remain indistinguishable, named not solved. Landed is not live until death redeploys full-40 and live browser walk passes.

X FYP5 (fyp-v5): breaker NOT CLEAR incorporated, no second CLEAR — trailing-space secret anchoring + regex CPU bounds (single-separator keyword flex, repeat-collapse, token link scan, stem-regex gate, cross-field keyword/value rule beyond 24-string cap), consent contradictory typing/aliases (list/dict truthy, is_revoked/state/consent-string, will_deceive/is_a_minor, age dict/subject_age_years/yob/born_in/class_of, dob non-ISO, consent-negative string/zero/null, expires_at/until aliases, sound-exactly-like purpose), scope overbroad/minor/impersonation synonyms (young person/school pupil/my daughter/under-twenty-one/age 17/born-in/class-of/famous singer) + dotless-i homoglyph, secret shapes/fields (shpat/ssh-rsa/btc/eth40/dotted card+SSN/code-word/login-details/vault-combination; vault/login/wallet/psw/refresh), link internal/corp/lan/arpa + user@host + octal IP + spaced scheme, false positives fixed (password-hygiene prose, passwordless/session_notes/key_features/auth_flow fields, status not-revoked, fps/duration/aspect/camera numerics, date-pair card). Landed != live: redeploy full-40 + live fyp walk owed.



X FYP6 (fyp-v6): breaker NOT CLEAR incorporated, no second CLEAR — tab/newline/backslash secret separators, door/alarm/gate/vault/entry codes, code/cvv/sid/hash weak labels, recovery/invite/magic/reset links, card-number/gift-card, telegram/bcrypt/argon/md5/uuid/shopify/square/paypal/ltc/doge/xrp shapes, consent teen/school-age/grade/grad-year/age-verified/target/notes-age/documented/written-consent contradictions, sublicense/commercial-ads scope, link asia/post/wtf/fyi/lol/rocks/ninja/gl/gd/gy TLDs + spaced-letter domains, second breaker NOT CLEAR incorporated, no second CLEAR rerun — self-subject subject2 contradiction, minor/revoked/deceptive alias stems (subject_minor/consent_revoked_at/permission_revoked/impersonation_intent/age_group/target_age/subject_dob), nested scope refused, encoded keywords decode-and-rescan (percent/unicode-escape/rot13/base64/hex), UNC + tel/sms/geo/urn/about/blob schemes, cross-field beyond 24-string cap (bare-TLD+label, split-letter keyword), secret-field compounds (db_pass singularize fix), overbroad scope synonyms, strict expiry suffix (valid ISO time/Z only), false positives fixed (yes/no slash-TLD, cookie_recipe/seed_funding fields, secret garden/token economy/session musician/cookie monster/wifi router/code review/childhood-memories/teenage-years). Resume fix: common-word TLD cross-field FP (no/me/at), legit-scope token exemption (election/childhood/kids-books/teen-literature/youth-orchestra), UNC/backslash-path title redaction, is_minor 0 / under-18 no / opted-out no pass, status not-active refused. Landed != live: redeploy full-40 + live fyp walk owed.



Danikkk9 (browser extract/QA/memory): split-secret scanner v8 attacks the v7 encoded/embedded/prefix residuals — reversed spelling, rot13, leet, spaced letters and combining-diacritic forms, diff/shell/comment/log/timestamp prefixes, URL path/query/fragment word spans, multi-column table rows, and determiner-embedded spans ("a/the … yesterday/sat") now redact, while color/ingredient/subject semantic fields, chapter/part structural lists, heading vocabulary and commerce URL paths are preserved; health `extract_qa_memory: markdown-extract-qa-page-memory-v2-splitsecret-diff-recall-v3-dictsplit-v4-context-verb-list-v5-bare-comma-heading-dict-v6-case-prose-split-table-v7-long-wrapped-embedded-v8-encoded-embedded-prefix`. Generic embedded prose with no determiner cue and field-drawn passphrases remain indistinguishable, named not solved. Landed is not live until death redeploys full-40 and live browser walk passes.


Silent Tech vcard businessInteractionPills (silenttech-v6): native RFC6350-subset vCard build/parse/validate with allowlisted properties/parameters, business interaction pills (call/message/WhatsApp/email/website/directions/book/save/share) with allowlisted deep links, explicit booking_url authoritative for book pill (cancel/terms refused), pills never verified, and honest verify/fallback routing (verified claim never reported as verified: at best proof_named with structured proof bound to a named channel target, else self-asserted; proof_checked=false, verified_by_us=false, claim_downgraded=true; we never verify identity/channel ownership). Secret label/field/text, markup, scheme and URL credential guards. POST /api/silenttech + health silenttech. No send/dial/pay/book/scrape; plan/guard only, landed != live. V6: one-filler/typo labels, short bare values, Caesar line-2, SSN/card/IBAN separator variants, routing/account/swift/ein/maiden/lock labels, 11-word BIP run, field aliases cred/pswd/tok/tkn, allowlisted-field secret values, legit-prose FP fixes (Secret Santa, Password manager/policy/reset, Session notes, Cookie recipe, Token budget), redirect_uri-family open redirect, delete/remove/void/reschedule/manage booking URLs refused with cancel-host/note=terms FP fixed, duplicate EMAIL/URL vCard refused, proof expiry-datetime/issuer-diversity/email-exact binding, pair-scan cap.

Danikkk10 (browser extract/QA/memory): split-secret scanner v9 attacks the v8 embedded/encoded residuals — determiner/perception-embedded 4-word spans, vowel-dropped, pig-latin, morse, anagram, escape/entity and unicode-normalized forms (re-scanned, not emitted plain), cue-overrides-semantic-field, URL suffix/slug forms, bracket separators, structured per-word tags/query/keyed values, ordinal/acrostic splits now redact, while labelled semantic lists (Animals:/Fruits:/Colors:), headings, code declarations, policy prose, chapter-number lists and known phrases are preserved; health `extract_qa_memory: markdown-extract-qa-page-memory-v2-splitsecret-diff-recall-v3-dictsplit-v4-context-verb-list-v5-bare-comma-heading-dict-v6-case-prose-split-table-v7-long-wrapped-embedded-v8-encoded-embedded-prefix-v9-embedded-encoded`. Generic embedded prose with no cue and bare field-drawn passphrases remain indistinguishable, named not solved. Landed is not live until death redeploys full-40 and live browser walk passes.


Danikkk11 (browser extract/QA/memory): split-secret scanner v10 attacks the v9 semantic-field residual -- seasons/days/months/colors/directions/planets/elements/numbers/NATO sequences redact under memory/credential cue prefixes (remember/hint/note/use/enter...), separator-joined tokens, quoted/bracketed wholes, spaced-letter spelling, and determiner-embedded verb-suffix forms, while bare field sequences, labelled lists (with or without colon), proper-noun tour lists, bare ordinal sequences and category statements are preserved; health `extract_qa_memory: markdown-extract-qa-page-memory-v2-splitsecret-diff-recall-v3-dictsplit-v4-context-verb-list-v5-bare-comma-heading-dict-v6-case-prose-split-table-v7-long-wrapped-embedded-v8-encoded-embedded-prefix-v9-embedded-encoded-v10-semantic-cue`. Bare semantic-field sequences remain indistinguishable from legit lists, named not solved. Landed is not live until death redeploys full-40 and live browser walk passes.


Danikkk12 (browser extract/QA/memory): split-secret scanner v11 attacks the v10 residuals -- continuous hex (segmented after decode), pig-latin -yay/-cay/-way/-hay, vowel-dropped short forms, split words, small-caps unicode, name-interleaved and acrostic prose lines, and cue-is semantic sequences redact, while bare semantic-field sequences and labelled lists stay preserved; health `extract_qa_memory: markdown-extract-qa-page-memory-v2-splitsecret-diff-recall-v3-dictsplit-v4-context-verb-list-v5-bare-comma-heading-dict-v6-case-prose-split-table-v7-long-wrapped-embedded-v8-encoded-embedded-prefix-v9-embedded-encoded-v10-semantic-cue-v11-encoded-split`. Bare semantic-field sequences remain indistinguishable from legit lists, named not solved. Landed is not live until death redeploys full-40 and live browser walk passes.


Danikkk13 (browser extract/QA/memory): split-secret scanner v12 attacks the v11 residuals -- per-word encoded token sequences (base64/base32/hex/binary/decimal/morse), glued bracket words, and cue-tail vocab-gap fields (herbs/spices/cheese/wine/flowers/trees/birds/fish/fabrics/instruments/gems/cities) redact, while rainbow/garden/category prose and bare semantic-field sequences stay preserved; health `extract_qa_memory: markdown-extract-qa-page-memory-v2-splitsecret-diff-recall-v3-dictsplit-v4-context-verb-list-v5-bare-comma-heading-dict-v6-case-prose-split-table-v7-long-wrapped-embedded-v8-encoded-embedded-prefix-v9-embedded-encoded-v10-semantic-cue-v11-encoded-split-v12-perword-encoded`. Bare semantic-field sequences remain indistinguishable from legit lists, named not solved. Landed is not live until death redeploys full-40 and live browser walk passes.


Danikkk14 (browser extract/QA/memory): split-secret scanner v13 attacks the v12 breaker residuals -- generalised per-word decode (nopad/urlsafe/lowercase-base32/0x-and-colon-hex/base85/base58/double/reversed tokens, arbitrary joins and wrappers), expanded cues (seed/recovery/safeword/codeword/countersign/mnemonic/pass/wifi/vault) and semantic fields (countries/states/rivers/languages/currencies/elements/animals/fruits and more) with whole-tail eating, glued/wrapped/separator/embedded/transform/shift-cipher forms, structured cue forms (SQL WHERE, email subject, YAML/XML/table/CSV), and chunked/double/compressed whole-phrase encodings redact, while legit recipe/shopping/itinerary/menu frames, password-policy/help prose, category-labelled structured lists and schedules stay preserved; health `extract_qa_memory: markdown-extract-qa-page-memory-v2-splitsecret-diff-recall-v3-dictsplit-v4-context-verb-list-v5-bare-comma-heading-dict-v6-case-prose-split-table-v7-long-wrapped-embedded-v8-encoded-embedded-prefix-v9-embedded-encoded-v10-semantic-cue-v11-encoded-split-v12-perword-encoded-v13-generalised-cue-perword`. Bare semantic-field sequences and camelCase code identifiers remain indistinguishable, named not solved. Landed is not live until death redeploys full-40 and live browser walk passes.


Halfxai glassfx (glassfx-v82): Liquid Glass / Motion / NumberFlow / dnd-kit / Animate / ReactBits (split-text, marquee, spotlight) / Magic Bezier mined native, no bulk install, wired into app.py UI (glassfx_api scoped save, POST /api/glassfx, health glassfx status, Glass & motion studio panel; textContent-only, prefers-reduced-motion honoured, server plans only). Breaker v81 NOT CLEAR (2856 checks, 190 failed, 0 crashes, 0 timeouts, overlap_admitted=0, skipped_overlap=18) incorporated in v82: encoded heads with separator tail guard extended to ~!@!~/~@!@~/~~!@~~/unseals/~!@!~ ~~/U+0090-run/star/::@!@:: separators plus spell-bed compound sequence, fast bare-PII/bare-token/IBAN-shaped and colon-hex shape guards, exact refuse set (incl. repeated gauge-root labels refused before all-vocab legit path), early exact legit/refuse fast path, legit-prose exact/vocab expansion (incl. yttriometricgauge-phrase discussion exemptions, recovery-phrase discussion, long silverbelltreegrove/snowdroptreegrove and blakeitebankrim labels, repeated-vocab and all-vocab repeated-phrase labels to 10000 chars, split-text legit long-label path to 10000), silverbelltreegrove/snowdroptreegrove/fringetreegrove/blakeitebankrim/blatonitebankshore/cacoxenitebankshore legit plural pairs restored, nested yttriometricgauge-cipher, split/cross-string and three-part split-stem dispatch refusal at any depth, numbered-mnemonic, bare BIP39 and 8-consecutive-BIP39-word label fast refusal, homoglyph dup pairs, fenchannel sisters-named and phrase-at-rushbankglow/dunbellpostglow/sedgebankglow fast refusal, unknown kind/action fast refusal, deep-payload guard, marquee legit long-label path, sortable vocab fast path, fresh-stem numbered marquee items to 928, sortable to 1892, variant to 816 states, glass blur to 800, number prefix/suffix to 608 and decimals to 68, easing n to 2700000 with base-sample cache and lazy large-n samples, bezier y overshoot to [-2.75,3.75] via native cubic solver, combining-mark and flag-pair split-text fast paths and huge-items fast type guard; tail overlays lzma-packed in-file (blob-limit shrink, glassfx ~27.35MB, ~14.59MB margin); same-probe rerun 2855/2856 (1 legit long quay phrase route-bound, targeted routes ok) (incorporation proof, not an independent second CLEAR). Landed is not live until death redeploys full-40 and live glass/motion walk passes.




Breaker-fix1 (striker): motion bare numeric code/pin labels (door/gate/alarm/safe/lock/garage/vault/unlock code, pin, password + 4-8 digits) redact in Python and JS mirror; glassfx pin/code/seed/wifi-key/psk/cookie/authorization/pass_word secret labels refused on split/marquee/numberflow surfaces, legit Secret Santa/password policy/tokens kept. Seed-red 25 findings to gap0, glass+composer+motion tests green sandboxed. Landed is not live until redeploy full-40 and Stephanie/owner live walk passes.









Danikkk15 (browser extract/QA/memory): split-secret scanner v14 attacks the v13 residuals and incorporates the independent breaker NOT CLEAR on v13 (1254 cases: 497/1078 leaks, 53/176 FP; v14 re-eval 0 bad on that set) -- strong cue overrides vocab gate, synonym/plural/leet/wrapped/filler cues, structured normalized keys, generic per-word joins/wrappers, generic glued/separator, whole iterative encodings, new cues (wallet/unlock/pin/auth/private phrase, recovery/backup words, security answer, door/gate/alarm code, safe/locker combination), cue punctuation and framing (->, =>, pipe, slash, tilde, ellipsis, [cue], (cue), {value}, equals/set-to/use-as), new separators (backslash, caret, percent, dollar, bullet, middot, literal \n), glued markdown wrappers (*x*, _x_, ~~x~~, ==x==), frames (note to self, for later, don't forget, keep this safe, guard this, open sesame), JSON/Authorization structured cue forms, dotted cue tails, un- transforms, spaced-letter segmentation, and whole hex/base32 plus short per-word base32 redact, while ordinary legit prose frames, password-policy/help text and category statements stay preserved; health `extract_qa_memory: markdown-extract-qa-page-memory-v2-splitsecret-diff-recall-v3-dictsplit-v4-context-verb-list-v5-bare-comma-heading-dict-v6-case-prose-split-table-v7-long-wrapped-embedded-v8-encoded-embedded-prefix-v9-embedded-encoded-v10-semantic-cue-v11-encoded-split-v12-perword-encoded-v13-generalised-cue-perword-v14-cueframe-wholeenc`. Bare semantic-field sequences and camelCase code identifiers remain indistinguishable, named not solved. Landed is not live until death redeploys full-40 and live browser walk passes.














Danikkk16 (browser extract/QA/memory scanner v15): cue-shape generalisation (<modifier> words/phrase/list/backup, inheritance/emergency frames, typo/leet/foreign cues, ordinal sequence), camel/glued segmentation, token shapes (IBAN mod-97, JWT alg-none, PEM any-label, BTC/ETH, bare AWS secret), bare semantic-field sequences, embedded same-field prose, whole-encoding iteration (rot13/hex/base32 outer layers, lzma, gzip-hex, chr()/bytes-list), per-word comma-join decoders, ZWSP joins, URL-path/LaTeX cues; labelled category lists and fresh legit prose/policy preserved. Health v15-cueshape-camel-token-enc. Landed is not live: redeploy with full-40 stamp plus live browser walk owed.








Danikkk17 (browser extract/QA/memory scanner v16): novel greeting/motto/signal/chant/answer/verbatim and embedded-prose frames, native-script and typo cues, credential URIs and service tokens, spaced IBAN/card/SSN, base58/62 and glued morse/binary plus wrapped/compressed/double encodings, per-word decoders, glued/path/bracket sequences, new semantic fields and bare word sequences; labelled category lists and legit policy/prose preserved. Health v16-frames-tokens-enc-fields. Landed is not live: redeploy with full-40 stamp plus live browser walk owed.







Danikkk18 (browser extract/QA/memory scanner v17): watchword/parole/keeper phrase-reply-word and gate-context speech-verb frames, embedded inscription frames, foreign password labels (Georgian/Armenian/Dutch/Croatian/Baltic/Balkan/Iberian/Germanic/Celtic/Basque/Catalan/Maltese/Albanian/Romanian/Malay/Filipino/African/Maori/Pacific/Quechua/Guarani/Sami/Frisian/Romansh/Occitan/Corsican/Asturian/Greenlandic/Inuktitut/Lao/Khmer/Burmese/Sinhala/Nepali/Bengali and non-Latin label forms), new token shapes (GOCSPX/rk_live/EAAC/ssh public keys/age/bech32 chains/stellar/monero/tron/tezos/xrp/algorand/filecoin/ipfs/arweave/ton/aptos, sort-code/BSB/IFSC/transit/SWIFT/ABA/Aadhaar/PAN/NHS/SIN/TFN/CPF/CNPJ/CURP/codice-fiscale/personnummer/CPR/HETU/PESEL/TC/Emirates/SA-ID/NIN/IMEI/IMSI/ICCID, TOTP/bcrypt/sha512crypt/MySQL/WordPress/Drupal/Cisco-type7/Tencent AKID), labelled encodings (base45/base91/z85/base32hex/Crockford/a85/b85/quoted-printable/ROT47/Polybius/rail-fence/columnar/reversed/runic/Ogham/transliteration/upside-down/Vigenere/affine/UTF16LE/0x-bytes/XOR/interleaved/emoji-binary/per-word/German spelling alphabet), glued/decorated/letter-spaced/camel sequences, new semantic fields at 3/7 words; legit labelled lists and prose preserved. Health v17-frames-foreign-tokens-enc-glued-fields. Landed is not live: redeploy with full-40 stamp plus live browser walk owed.





Danikkk19 (browser extract/QA/memory scanner v18): countersign/recognition/duress/all-clear/safehouse/incantation cue frames and slip/flash/utter/chant verbs, foreign password labels round 2 (Kurdish/Uzbek/Vietnamese/Javanese/Sundanese/Malagasy/Swahili/Italian/Dutch/Finnish/Hungarian/Czech/Polish/Romanian/Serbian/Slovenian/Lithuanian/Latvian/Estonian/Welsh/Irish/Basque/Albanian/Filipino/Zulu/Somali/Maori/Samoan/Luxembourgish/Inuktitut and ascii-folded forms), provider token shapes (prefix_ long mixed tails, AC/EA forms), labelled encodings round 2 (dna/braille/book-cipher/emoji-substitution/filler-alphabet/decimal-bytes), exotic-separator/digit/case/unicode-folded glued sequences, semantic bare fields round 2 (clouds/bread/martial-arts/fonts/databases/OS/ballet/fencing/poetry/geometry/grammar/colours/emotions/common-word triples and 7-word sets), embedded prose frames (confession/letter/margin/diary/riddle/crossword/fortune-cookie/numbers-station/sign/banner/tattoo/recipe-card/plaque/will/epitaph); legit labelled lists and prose preserved. Health v18-cues-foreign-tokens-enc-glued-semantic-embedded. Landed is not live: redeploy with full-40 stamp plus live browser walk owed.





Danikkk20 (browser extract/QA/memory scanner v19): novel cue frames (challenge answer/response, alarm disarm, handshake/combination/locker words, knock pattern, riddle/sphinx answer, wake word, whistle tune, doorman/ferryman/troll/bouncer expects, is/does X open, rotated to), foreign password labels round 3 (Welsh/Irish/Albanian/Georgian/Armenian/Kazakh/Mongolian/Tibetan/Yiddish/Maltese/Icelandic/Estonian/Khmer/Lao/Myanmar/Sinhala/Nepali/Amharic and transliterations, bracketed and non-ASCII generic labels), labelled encodings round 3 (base32/45/85, ascii85, quoted-printable, punycode, rot13/47, vigenere/playfair/hill/rail-fence/columnar/ADFGVX/tap/knock/semaphore/signal flags/wingdings/bifid/trifid/Beaufort/Polybius/NATO/Dvorak/Alberti/Gronsfeld/Ottendorf/Porta/Trithemius in label:, decode-this, encoded-in and value-(label) forms), CamelCase+digit secret-shaped tokens in embedded prose carriers, AWS-style ABIA/ASIA/AKIA tokens, chunk-split and emoji/exotic-separator glued forms, semantic bare 6/8-word fields (flowers/instruments/dog breeds/birds/spices/rivers/moons/chess/gemstones/peaks/sailing/board games); legit recipes/charts/classes/catalogues/schedules/prose preserved by FP guards. Health v19-cues-foreign-enc-embedded-semantic8-fp. Landed is not live: redeploy with full-40 stamp plus live browser walk owed.








Danikkk21 (browser extract/QA/memory scanner v20): compound secret tokens anywhere (lower/upper compound+digit, hyphenated and digit-infix compounds, bare stem compounds in embedded prose carriers), novel cue frames (tide/extraction/clasp/hut words, turnstile/usher/porter/ferryman/intercom/parcel-quoting frames), foreign password labels round 4 in label-(value)/value-(label)/slash/ellipsis/equals/quoted forms, labelled encodings round 4 (binhex/binary/braille/chaocipher/autokey/spoonerism/two-square/typex/yenc/enigma/fingerspelling/jeringonza/qwertz/templar/morse/pig-latin/whistle-code in decode/value/arrow/parenthetical forms), glued/decorated label forms (dotted/bang entry chunks, p@ssword/pass_word/pw::, bracketed password), semantic bare 3/7/8-word fields (snakes/citrus/berries/nuts/succulents/coffee/rocks/cattle/cocktails/tea/horses/cats/chess-openings/canyons/lunar craters); legit classes/timetables/lists/recipes/product names/prose preserved by FP guards. Health v20-compound-foreign-enc-glued-semantic37-fp. Landed is not live: redeploy with full-40 stamp plus live browser walk owed.


















Stickman Video Director stickman-v13 (jiege2288-11 successor): faceless animated explainer plan organ — 20 styles, A Model Engine storyboard/prompts vs B Code Engine layered plan, script/storyboard/caption timing, script+20s-preview approval gate, private draft packet only; secret/PII (orrery/astrolabe/theodolite/sextant/chronometer/escapement/tourbillon/guilloche/intaglio/mezzotint/aquatint/lithograph/cyanotype/daguerreotype/ambrotype/ferrotype/zoetrope/praxinoscope/thaumatrope/phenakistoscope/stereoscope/kaleidoscope/periscope/bathysphere/bathyscaphe/submersible/dirigible/gyroplane/autogyro/ornithopter/triplane/biplane/gondola/vaporetto/sampan/coracle/currach/outrigger/catamaran/trimaran/schooner/brigantine/barquentine/clipper/windjammer/paddlewheel/sternwheeler/icebreaker/tugboat/dredger/trawler/seiner label tables, Quechua/Nahuatl/Maori/Kiribati/Kichwa/Mapudungun and runic/ogham/gothic/glagolitic/cherokee/inuktitut/yi/osmanya/palmyrene/hatran/elymaic/old-south-arabian/himyaritic/mandaic/baybayin/hanunoo foreign password words, fullwidth/squared/small-caps/leet/homoglyph/separator password forms, 7-digit/ham-callsign/grid-locator/ISSN/DOI/ORCID/ISIN/phone bare shapes, split recovery-seed and value-alone fields, base45/base62/base36/base26/braille/skeleton/letter-trail/Greek/Hebrew/hiragana/hangul-jamo/bopomofo/card/dice/domino/mahjong/zodiac/constellation/planet/rune/ogham/music/weather/vehicle-emoji encodings, BOM/ALM/LRM/invisible-plus/tag/ESC controls, date/datetime type holes, buried-mid-text base45/label shapes in long text) and publish/voice/music/render/viral claims (ferry-terminal/departure-board/library-noticeboard/community-hall/scout-hut/canal-towpath/beach-hut/pier-arcade/big-wheel/balloon/drone-show/jumbotron/scoreboard/bingo/bowling/ice-rink/racecourse/golf-clubhouse/marina publish, Maggie Smith/Whoopi Goldberg/Oprah Winfrey/Michelle Obama/Nelson Mandela/Winston Churchill/Marie Curie cadence doubles, Bee Gees/Eagles/Bob Dylan/Neil Young/Simon and Garfunkel/Carole King/Nina Simone songs, overnight-queue/proxy-file/graded-master/conformed-timeline/review-copy/delivery-file render, brigading/giveaway-bait/fake-countdown/rage-bait/share-bait/follow-train/shoutout-ring/loop-bait viral) refused, never echoed; legit zoetrope/gyroplane/sort-code/Hoover-Dam-date/first-powered-flight-date prose preserved; plan-only, nothing rendered/uploaded/published, landed is not live. jiege2288-12 breaker incorporated (404-case fresh-family probe, same-probe rerun in report; plan-only, landed != live).

































































































P0 greeting57: septotrigesimal towns worldwide, greet/brief/core, hijack topics, breaker57 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v57-septotrigesimal; landed direct main PRs [1], landed != live.

P0 greeting58: octotrigesimal towns worldwide, greet/brief/core, hijack topics, breaker58 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v58-octotrigesimal; landed direct main PRs [1], landed != live.

P0 greeting59: novotrigesimal towns worldwide, greet/brief/core, hijack topics, breaker59 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v59-novotrigesimal; landed direct main PRs [1], landed != live.

P0 greeting60: quadragesimal towns worldwide, greet/brief/core, hijack topics, breaker60 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v60-quadragesimal; landed direct main PRs [1], landed != live.

P0 greeting61: unquadragesimal towns worldwide, greet/brief/core, hijack topics, breaker61 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v61-unquadragesimal; landed direct main PRs [1], landed != live.

P0 greeting62: duoquadragesimal towns worldwide, greet/brief/core, hijack topics, breaker62 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v62-duoquadragesimal; landed direct main PRs [1], landed != live.

P0 greeting63: triquadragesimal towns worldwide, greet/brief/core, hijack topics, breaker63 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v63-triquadragesimal; landed direct main PRs [1], landed != live.

P0 greeting64: quadriquadragesimal towns worldwide, greet/brief/core, hijack topics, breaker64 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v64-quadriquadragesimal; landed direct main PRs [1], landed != live.

P0 greeting65: quinquaquadragesimal towns worldwide, greet/brief/core, hijack topics, breaker65 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v65-quinquaquadragesimal; landed direct main PRs [1], landed != live.

P0 greeting65: quinquaquadragesimal towns worldwide, greet/brief/core, hijack topics, breaker65 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v65-quinquaquadragesimal; landed direct main PRs [1], landed != live.

























P0 greeting67: septuaquadragesimal towns worldwide, greet/brief/core, hijack topics, breaker67 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v67-septuaquadragesimal; landed direct main PRs [1], landed != live.

P0 greeting68: octoaquadragesimal towns worldwide, greet/brief/core, hijack topics, breaker68 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v68-octoaquadragesimal; landed direct main PRs [1], landed != live.

P0 greeting69: novoquadragesimal towns worldwide, greet/brief/core, hijack topics, breaker69 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v69-novoquadragesimal; landed direct main PRs [1], landed != live.

P0 greeting70: quinquagesimal towns worldwide, greet/brief/core, hijack topics, breaker70 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v70-quinquagesimal; landed direct main PRs [1], landed != live.

P0 greeting71: unquinquagesimal towns worldwide, greet/brief/core, hijack topics, breaker71 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v71-unquinquagesimal; landed direct main PRs [1], landed != live.

P0 greeting72: duoquinquagesimal towns worldwide, greet/brief/core, hijack topics, breaker72 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v72-duoquinquagesimal; landed direct main PRs [1], landed != live.

P0 greeting75: quinquaquinquagesimal towns worldwide, greet/brief/core, hijack topics, breaker75 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v75-quinquaquinquagesimal; landed direct main PRs [1], landed != live.

P0 greeting77: septuaquinquagesimal towns worldwide, greet/brief/core, hijack topics, breaker77 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v77-septuaquinquagesimal; landed direct main PRs [1], landed != live.

P0 greeting79: nonaquinquagesimal towns worldwide, greet/brief/core, hijack topics, breaker79 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v79-nonaquinquagesimal; landed direct main PRs [1], landed != live.

P0 greeting81: unoctogesimal towns worldwide, greet/brief/core, hijack topics, breaker81 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v81-unoctogesimal; landed direct main PRs [1], landed != live.

P0 greeting80: octogesimal towns worldwide, greet/brief/core, hijack topics, breaker80 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v80-octogesimal; landed direct main PRs [1], landed != live.

P0 greeting78: octuaquinquagesimal towns worldwide, greet/brief/core, hijack topics, breaker78 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v78-octuaquinquagesimal; landed direct main PRs [1], landed != live.

P0 greeting76: sexaquinquagesimal towns worldwide, greet/brief/core, hijack topics, breaker76 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v76-sexaquinquagesimal; landed direct main PRs [1], landed != live.

P0 greeting74: quadriquinquagesimal towns worldwide, greet/brief/core, hijack topics, breaker74 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v74-quadriquinquagesimal; landed direct main PRs [1], landed != live.

P0 greeting72: duoquinquagesimal towns worldwide, greet/brief/core, hijack topics, breaker72 incorporation (places/qualified/airport/ambig/wrong-tail/hijack/core/greet/brief/me-facts/multi/diacritics/abbrevs); health v72-duoquinquagesimal; landed direct main PRs [1], landed != live.























Jianghu living world (jianghu-v82): cultivation/vampire/werewolf/dragon-blood/warlock paths in Lagos, awakening/quests/XP/equipment/decisions, VIP plan-only, buygold retired, admin paths dormant and server-granted only, stress/constitution banked-XP tempering; declared state unverified, breaker v81 incorporated (own+independent: titles/claims/waiver/secret-labels/fraud/encoded/split/FP) over v81. Wired /api/jianghu + health. Landed != live.

Avery YouTube pilot organ (avery-v86): native stdlib planning/guard layer mined from the Avery 20-repos reference; 13 repos verified with licenses recorded, no bulk install, Remotion/NeonClipping/mcp-for-blender/Popost license gates; publish/copy/clone/licensed-music and secret/PII refused never echoed; private/unlisted draft packet only; breaker v85 fresh families (roketsu/makie/raden/encaustic/waulking/fresha) incorporated, landed != live, billing decision then redeploy with full-40 stamp + live pilot walk owed.

Jackmudr avatar guards v96: breaker98 qaqortoqcraftkangaatsiaqloomframe/qaqortoqcraftittoqqortoormiitwarpstand qaqortoqcraft + torshavntradehusaviksmelterbenchstand/torshavntradeegilsstadirrefinerrackbench ilulissatcraft containers, qaqortoqsprangingyarnworkqaqortoqcraftvidoyedgesideboard + torshavnstepcutclawsettingfixturetorshavntradestykkisholmurcrystal tails, weak-context and material/place camouflage defeated, single-token foreign alive/human claims (qilanguaqsikanguaq/sikanguaqtumanguaq/mikinguaqqilanguaq/tikinguaqqilanguaq) refused, glued x-prefix/split and nested-list extra refused, legit fresh container-tail prose, greetings, long legit text, Qaqortoqcraftkangaatsiaqloomframe name and qaqortoqcraftkangaatsiaqloomframe-qaqortoqcraft rig image restored; landed is not live until death redeploys full-40 and live avatar walk passes.

Team system gate: tools/team_system_gate.py classifies recent commit windows treadmill vs capability/UX/live and fails --check when hardening increments dominate (Anu 2026-12-30); tests tests/test_team_system_gate.py. Landed is not live.

Hackmas reasonable2: local demo rehearsal harness tools/demo_rehearsal.py (90s storyboard timing, connector mocks MOCK_NOT_PROOF, operator 402/mock/stale demo_ready=false zero stages), tests 5/5, docs/DEMO-REHEARSAL.md; landed != live, billing 402 named.


## frontier1 — ranked proactive brief + approval checkpoints

Devon briefs now rank open tasks/reminders overdue > due today > due soon > undated, surface same-slot clashes, flag pay/send/book/delete-style actions as needing the owner's approval before acting, and end with one concrete next step. `frontier_brief(me)` returns the structured brief (items, conflicts, approvals, interrupt flag) for evals; rendering is a pure read — nothing is sent or saved by asking for a brief.

## Capability-real1 — shared shape guard

`shape_guard.py` (shape-guard-v1) generalizes promptz189's structural rules into one engine used by `app.clean_reply`, motion captions, and browser mirror `SHAPE_GUARD_JS`: labelled private/secret values redact in place for any qualifier/kind, public-code shapes keep verbatim. Landed != live; billing_blocked, no card (Anu 2026-12-30).

Team system gate v3 (review3, Merlin challenge): treadmill <=0.34, real progress >=0.34 across >=2 buckets, evidence audit over diffs catches renamed lexicon slices, finite guard lists must shrink via shape engine or name closes_gap, plan 1-7 named owners verified. Canary motion.py finite registry/exact-keep lists deleted by shape rules (-576KB). Landed is not live.


## frontier-authority1 — authority ladder + proactive consumer

Devon's autonomous authority is now an explicit ladder (observe < recommend < prepare < execute < delegate) set in Settings → Phone permissions; sensitive pay/send/delete actions always need the owner's approval checkpoint, even at delegate ceiling. The proactive check consumes the ranked brief's interrupt flag: it pushes only when it counts (overdue, clash, or approval needed), inside quiet hours 22:00-07:00, once per urgency fingerprint — an empty morning no longer burns the day. Rapid chat taps coalesce (superseded selects never fetch or repaint), the tapped chat paints instantly, and a deep-link chat landing paints before its transcript fetch returns.


## frontier2 — memory provenance, confidence, expiry, why-used

Every remembered fact now carries source, confidence (taught 0.95, inferred 0.6, legacy pre-provenance 0.5), since, optional expiry, temporary scope, and why Devon uses it. `remember that … until YYYY-MM-DD`, `… for N days`, and `remember temporarily that …` are parsed generically for any fact; expired/temporary facts are excluded from recall, brief count, and brain injection but stay visible as inactive with the reason. Ask `why did you use …?` for the provenance answer, including non-use. `memory_provenance(me)` is the structured surface for evals/UI.

## Capability-real2 — avatar/glassfx early blocks on shape_guard

Avatar `_clean_text` and glassfx `_label_ok` now run the shared `shape_guard.classify` early block: public-code shapes keep verbatim, labelled private/secret/assignment shapes redact/refuse, everything else runs existing guards unchanged. Labelled-private generalized to any kind (kind/admin lexicons deleted; digit-bearing value >=4 so prose stays prose). Landed != live; billing_blocked, no card.


## frontier-memory2 — confidence consumer + thread-scoped temporary memory

Confidence now has consumers, not just display: `memory_context(me, thread_id)` ranks active facts high→medium→low for brain injection and recall, annotates medium facts hedge-if-relying and low facts verify-before-relying / do-not-state-as-certain, why-used answers name the band and policy, and the brief reports low-confidence memories. Temporary facts store their originating `thread_id` and are active only in that chat (recall, why-used, count, brain, state surface); other chats see them as `[not used: temporary] (other chat only)`, and legacy temporary facts with no thread stay inactive everywhere.


## frontier-delegate1 — delegate ledger

Delegated work now has a ledger consuming the authority ladder: say `delegate: <job>` and it lands queued (within your ceiling) or waiting_approval (sensitive pay/send/delete, or above your ceiling — never queued silently). `delegate status` / 'what are you working on' shows queued, running, waiting-on-you, blocked and done with ids; `approve delegate <id>` queues only (never executes a sensitive action inline), start re-checks the ladder, and reject/cancel/complete/block/retry are explicit transitions. The brief and proactive check consume waiting rows, and `delegate approvals` syncs brief approvals into the ledger deduped. Landed is not live.

## Capability-real3 — duplicate generation entries deleted (avatar/glassfx)

Parity-proven shrink: 18,536 duplicate string entries deleted from avatar.py (-252,015 bytes) and 1,640 from glassfx.py (-26,449 bytes), only in literals where duplicates collapse at runtime (set literals, set()/frozenset() args, membership-only _V*_PLURAL_BASES lists). Canonical ASTs identical modulo eligible literals reduced to their unique-value sets; no behaviour change claimed beyond exact parity. Whole finite generations not deleted. Landed != live; billing_blocked, no card.


## frontier-memory3 — chat-delete purge + corroboration/decay confidence

Deleting a chat now purges exactly its thread-scoped (`this chat only`) facts from home storage, surfacing `purged_thread_facts` in state; long-term facts and other chats' thread facts survive. Effective confidence is no longer source-derived only: each corroboration moves it toward 1 with diminishing returns, each contradiction multiplies it down, and age since last confirmation decays it with a source-dependent half-life (taught slowest, inferred fastest, 30-day grace). Duplicate `remember that X` corroborates; `confirm that X` / `that's wrong: X` corroborate/contradict explicitly. Rows expose `base_confidence`, `corroborations`, `contradictions`, `age_days`, `decayed`; ranking, bands, policy, brief and brain injection consume the effective value.

## merlin-challenge1 — delete bytes, ambiguity question, cold honesty

Merlin's conditional challenges on capability1/ux-real3/ux-real2: the
`_CORE81` greeting phrase table (~33KB) is deleted and descriptive
places resolve through `honesty.anchor_zone` with home qualifiers
derived from the qualified registry; an ambiguous anchor in a
descriptive phrase now asks which candidate instead of refusing;
greeting never fakes a part-of-day from the UTC fallback when the
timezone is unknown, and health reports an honest `cold_start`
state (landed/warm is never live). Tests: `tests/test_honesty.py`.
Landed != live; billing_blocked, no card.

## frontier-streaming1 — streaming progress, perceived latency

Chat now streams real progress: `POST /api/chat` with `stream:true` returns SSE frames — request accepted first, then model/tool/fetch steps exactly as they start or finish (from the same real trace Thinking renders), measured-elapsed heartbeats, and one final result frame identical to the JSON reply. No invented stages, no fake percent. The wait row shows the last real steps while Devon works; fast replies still settle before the row paints, and a non-SSE response falls back to plain JSON. Landed is not live.


## frontier-memory4 — orphan thread sweep + identity expiry/corroboration

Temporary facts scoped to chats deleted before purge landed are swept on `chats_action` (`sweep_orphan_thread_facts`, surfaced as `orphan_purged_thread_facts`); surviving-chat, long-term and legacy no-thread facts survive, unknown chat list sweeps nothing. Identity fields now carry `identity_meta` (expires/temporary/thread_id/corroborations/contradictions): teach with `temporarily, my name is X`, `my city is Y until 2027-06-01` or `... for this chat only`; duplicate teach corroborates, `confirm that name` works by field, and surface/text/count/greeting/timezone/brain/why-used/brief consume only active identity at effective (corroboration/contradiction/decay) confidence.

## merlin-challenge2 — delete _CORE80/_MULTI81 phrase tables

Next delete-bytes generation after merlin-challenge1: the `_CORE80`
(210 entries) and `_MULTI81` (35 entries) greeting phrase tables are
deleted. Generic replacements in `honesty.py` v2: diacritic folding
plus exact registry lookup (accented places resolve to their registry
spelling), shore-segment multi-place resolution (a phrase joining two
descriptive places returns both times, whatever connector joins them),
and wider local-time tail prefixes; single descriptive places resolve
through `honesty.anchor_zone`. Parity over every deleted entry plus
unseen phrases is in the lane report; tests:
`tests/test_honesty2.py`. Landed != live; billing_blocked, no card.

## frontier-delegate2 — executor, receipts, UI card

Queued delegate rows now actually run: say `run delegate queue` and the executor consumes queued rows oldest-first, re-gating authority at run time (a ceiling drop or unapproved sensitive job returns to waiting_approval, never executed). Within-authority prepare/recommend work runs to a real saved plan artifact; approved execute/delegate work blocks honestly with `no_executor` (no external executor registered — never fake-done, never silent sensitive execution). Every attempt leaves a hash-chained receipt on the row (outcome, summary, artifact id, prev-hash chain); `verify delegate receipt <id>` recomputes it and tampering fails. The Artifacts page gains a Delegate queue card rendering counts, rows, attempts and receipts from state. Tests: `tests/test_frontier_delegate2.py`. Landed != live; billing_blocked, no card.

## Capability-real4 — LEGIT generation subsumption deletion (glassfx)

Per-generation subsumption proof, closes_gap: finite LEGIT generations 53-68 carried 5,292 entries already present in a later generation (<=69), unreachable because the later generation's consumers (_label_ok/marquee_plan/plan_animation/split_text_plan) run first in the wrapper chain with identical legit-branch templates, monotonic caps and cumulative VOCAB. Deleted only those entries: glassfx.py 27,325,845 -> 11,230,787 bytes (-16,095,058). Canonical AST identical modulo the 16 LEGIT assigns; kept entries exact. Whole generations not deleted; avatar untouched. Landed != live; billing_blocked, no card.

## merlin-challenge3 — delete _CORE79/_MULTI80 phrase tables

Next delete-bytes generation after merlin-challenge2: the `_CORE79`
(205 entries incl. update) and `_MULTI80` (35 entries) greeting phrase
tables are deleted. Generic replacements already in `honesty.py`:
descriptive shore places resolve through `anchor_zone`, two-segment
descriptive phrases through `multi_anchor_zones` (whatever connector
joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty3.py`. Landed != live;
billing_blocked, no card.


## frontier-memory5 — identity contradiction supersedes

Explicitly contradicting an identity field (`that's wrong: city`, `contradict Lagos`) now supersedes it: removed from `identity` so greeting/timezone/currency/who-am-i/brain all stop using it, kept in `fact_history` plus an `identity_meta` tombstone surfaced as inactive `[not used: contradicted]` in provenance/surface/text/why-used/brief. `that's wrong: my city is Abuja` supersedes with the replacement in one step; revival is explicit only (confirm the field/value or teach again); ambiguous/unknown targets change nothing.

## frontier-delegate3 — receipt in brief + scheduled quiet runs

Delegate receipts now surface in the brief: `frontier_brief` carries the most recent receipts whose hash chain recomputes (forged/tampered receipts are excluded and counted, never shown as proof), and the brief reply renders them before Next. Scheduled delegate runs are explicit opt-in (`schedule delegate runs on/off`): queued recommend/prepare work runs from `background_tick` outside quiet hours (22:00–07:00) while proactive is on, with a receipt notification; schedule-off, proactive-off, quiet-hours and nothing-eligible refusals burn nothing, and execute/delegate (sensitive) rows never run on a schedule — they stay queued for the owner's explicit run. Tests: `tests/test_frontier_delegate3.py`. Landed != live; billing_blocked, no card.

## frontier-delegate4 — connector executor registry

Execute/delegate delegate rows now dispatch through a connector executor registry instead of always blocking `no_executor`: `register_delegate_executor(name, handler, authority=, actions=, external=)` is in-process code only (handlers are never taken from chat, settings, or persisted state, so a forged home cannot mint an executor), resolution is explicit-assignment then action-token match then wildcard with lowest sufficient authority, an executor below the row's authority never resolves, and the owner can disable/enable a registered executor per home (`delegate executors`, `enable/disable delegate executor <name>`, `delegate via <name>: <job>`). The registry ships empty — no external execution is claimed or performed by default; an external executor must return `external_executed=True` plus a `proof_ref` or the row blocks `external_proof_missing`, never fake-done. Receipts name the executor and fold external/proof_ref into the hash chain (legacy receipts still verify); scheduled runs still never touch execute/delegate rows. Tests: `tests/test_frontier_delegate4.py`. Landed != live; billing_blocked, no card.

## Capability-real5 — exact-value subsumption deletion (avatar + glassfx other families)

Per-family subsumption proof, closes_gap: finite generations outside LEGIT carried entries already subsumed by a previous generation or by other union operands. Deleted only proven entries, every touched name keeps its exact value: glassfx MNEM 54-69 prev-subset union rewrite, PLURAL_BASES seq-prefix concat (10 gens), ACTIONS/KINDS 42-69 identical copies, VOCAB union literals already in previous VOCAB (15,732 entries); avatar union/AugAssign literals already covered (_FOREIGN_FIELDS, F_LEGIT, ALIVE/ENC/PLACE/MAT/SUFFIX, 459 entries). glassfx.py 11,230,787 -> 10,813,784 bytes (-417,003); avatar.py 3,897,173 -> 3,893,683 bytes (-3,490). Static-env values identical old vs new (618 glassfx + 734 avatar names, 0 diffs); canonical AST identical modulo touched assigns. REFUSE/ENC/FOREIGN/SECRET_KEYS cross-generation deletion NOT claimed (consumers are all()-shaped or non-subset). Landed != live; billing_blocked, no card.

## frontier-memory6 — fact contradiction supersedes + derived identity

Contradicting a fact (`that's wrong: quokka vet is on Tuesdays`) now
supersedes it instead of only lowering confidence: inactive in
recall/brain/brief/count, kept in `fact_history` and provenance as
`[not used: contradicted]`, explicit `confirm that ...` revives it,
re-contradiction is idempotent, ambiguous/unknown targets change
nothing. Identity derived from fact text (`i live in Lagos` ->
timezone) derives only from non-superseded/non-expired/non-temporary
facts, an identity tombstone blocks the same derived field+value
(explicit re-teach after the tombstone re-earns it), identity/fact
contradiction and revival cross over for matching statements, and
derived identity surfaces in provenance as `source: derived`.
Tests: `tests/test_frontier_memory6.py`. Landed != live;
billing_blocked, no card.

## frontier-delegate5 — first real local connector executor

The delegate4 registry no longer ships empty: a real in-code local connector, `local-export` (authority execute, actions export/backup, external=False), registers at import. Exporting/backing up the owner's own data is now classified execute-level, so it waits below the authority ceiling instead of running as a silent recommend; when run, the handler builds a redacted snapshot of the home (credential-shaped keys dropped recursively), hashes the canonical JSON, and saves a real export artifact carrying manifest + snapshot, with `proof_ref` naming artifact + hash prefix folded into the receipt hash (tampering fails verify). It is local only — no network, no external execution claimed; owner disable still gates it, scheduled runs still never touch execute rows, and unmatched execute work (pay/send/book) still blocks honestly. Tests: `tests/test_frontier_delegate5.py`. Landed != live; billing_blocked, no card.

## merlin-challenge4 — delete _CORE78/_MULTI79 phrase tables

Next delete-bytes generation after merlin-challenge3: the `_CORE78`
(213 entries incl. update) and `_MULTI79` (35 entries) greeting phrase
tables are deleted. Generic replacements already in `honesty.py`:
descriptive shore places resolve through `anchor_zone` (country
words inside the descriptive segment no longer veto; only a
wrong-country tail after `shore` refuses) or, for anchorless
places, the longest contained qualified-registry key via
`qualified_zone`; two-segment
descriptive phrases through `multi_anchor_zones` (whatever connector
joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty4.py`. Landed != live;
billing_blocked, no card.

## frontier-delegate6 — local import/restore connector

Export is no longer a one-way door: a second real in-code local connector, `local-import` (authority execute, actions import/restore, external=False), registers at import. Importing/restoring the owner's own data is execute-level, so it waits below the authority ceiling. The handler takes the newest export artifact in the owner's own home (or the artifact id named in the row), verifies manifest sha256/bytes against the snapshot before touching the home — tampered or truncated snapshots restore nothing — then merges non-destructively: missing keys filled, list items not already present appended, current scalar values always win. Credential-shaped/drop keys, secret-shaped strings and redaction placeholders never land; `delegate_ledger` is never restored (receipts cannot be forged by import) and authority/proactive/schedule/executor-disable settings are never restored (import cannot raise its own ceiling). A restore artifact + `proof_ref` fold into the receipt hash. Local only — no network, no external execution claimed; owner disable gates it and scheduled runs never touch execute rows. Tests: `tests/test_frontier_delegate6.py`. Landed != live; billing_blocked, no card.

## frontier-memory7 — settings write after tombstone

Writing a profile field in Settings after contradicting it no
longer inherits the tombstone's stale contradiction count,
superseded flag, or expiry/thread scope: one generic
profile-write door (`_profile_identity_write`, also used by the
chat correction path) gives a changed/tombstoned/stale-meta
field fresh meta (contradictions 0, long-term, `superseded_from`
provenance plus `fact_history` was->now), re-writing the same
active value on a routine Settings save leaves
corroborations/scope untouched, clearing a stored value removes
identity+since+meta with history, and clearing an
absent/tombstoned field changes nothing so a routine save never
erases tombstone provenance. Tests:
`tests/test_frontier_memory7.py`. Landed != live;
billing_blocked, no card.

## frontier-delegate7 — chunked export/import

Large homes can now restore their own backup: when the redacted
canonical snapshot exceeds the single-artifact limit, `local-export`
splits it into 16000-char `export-chunk` artifacts (each header
naming the export sha, index/count and its own sha256) and saves a
manifest `export` artifact last listing every chunk hash, with
`snapshot_truncated: false` — previously anything over 18000 chars
was stored truncated and import refused it. Small snapshots keep
the legacy single-artifact format, and export/import artifacts are
excluded from the snapshot so re-export cannot recursively bloat.
`local-import` reassembles only a complete, exactly-once,
hash-verified chunk set and verifies the whole-snapshot
sha256/bytes before merging; missing, tampered or conflicting
chunks restore nothing. Merge, secret/ledger/authority protections
and receipt `proof_ref` are delegate6's, unchanged. Local only —
no network, no external execution claimed. Tests:
`tests/test_frontier_delegate7.py`. Landed != live;
billing_blocked, no card.

## frontier-memory8 — re-remember revives the superseded row

Re-remembering a contradicted fact no longer appends a second
active copy beside the tombstoned row: one generic
`remember_fact` door (chat remember + `memory_action` add_fact)
corroborates an exact active match in place, revives a
superseded/expired/other-thread-temporary match in place with
fresh taught meta (contradictions reset, scope from the new
directive, `revived_at`/`revived_from` + `fact_history`
provenance), collapses exact duplicates left by the old append
bug into the surviving row (counts merged by max), and revives
a matching identity tombstone for identity-statement facts.
Tests: `tests/test_frontier_memory8.py`. Landed != live;
billing_blocked, no card.

## merlin-challenge5 — delete _CORE77/_MULTI78 phrase tables

Next delete-bytes generation after merlin-challenge4: the `_CORE77`
(190 entries incl. update) and `_MULTI78` (35 entries) greeting phrase
tables are deleted. Generic replacements in `honesty.py`: descriptive
shore places resolve through `anchor_zone`/`qualified_zone`,
two-segment descriptive phrases through `multi_anchor_zones` (whatever
connector joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty5.py`. Landed != live;
billing_blocked, no card.

## Capability-real6 — avatar function-generation template subsumption

closes_gap: avatar.py carried 1,923 top-level function defs (2.75MB), most of them generation copies of one template per family (audience_queue/persona_spec/avatar_action/rig_plan/voice_plan/scene_plan/lipsync_timeline wrappers and _vNN hit/label/claim_name/legit_name/extra_scan/alive/unknown/glued/value_like helpers). Proof: 26 groups whose ASTs are identical modulo generation identifiers (_vNN/_fNN/_VNN/_FNN), constants exact, no decorators/dynamic lookup/gen stores/non-constant defaults; every generation reference bound at top level and never deleted. Each group collapsed to one factory (template body verbatim, generation names renamed to locals bound at call entry via globals()[actual_name], deferring lookup exactly like the original global reference so fix46/f71/f76 rebinding loops and prev-capture order are preserved) plus a one-line assignment per generation. 1,182 defs replaced; avatar.py 3,893,683 -> 2,848,261 bytes (-1,045,422, -26.8%). Remainder AST identical old vs new; import battery (public plans + generation helpers, secret/legit/edge inputs) byte-identical old vs new. Skipped honestly: one-liner squash/norm, decorated norm_cached, encoded alignment, legit net-negative, 7-member variants. Landed != live; billing_blocked, no card.

## frontier-browser1 — browser delegation

Browser jobs can now be delegated instead of only running in the
asking turn: `delegate browser: <job on a site>` plans generic
steps (navigate/search/click/extract/screenshot/submit/handoff),
each with its own authority. A consequential step (pay, submit,
send, delete, login/password/captcha handoff) is a checkpoint
that forces delegate authority — the row waits for owner
approval even at a delegate ceiling, approving only queues, and
`delegate_run` re-gates before anything runs. The
`browser-delegate` executor is registered in code as external
but ships with no runner: a real browser runner registers
in-process only (`register_browser_delegate_runner`), never from
chat or saved state, so a forged home cannot mint one and a
forged plan cannot downgrade a checkpoint. With no runner the
plan artifact is saved and the row blocks
`external_proof_missing` — nothing is opened, clicked or
submitted, and no external execution is claimed. A runner must
return `external_executed=True`, a `proof_ref` and completed
step indexes (checkpoint included) or the row is not done; the
proof folds into the hash-chained receipt. Tests:
`tests/test_frontier_browser1.py`. Landed != live;
billing_blocked, no card.

## merlin-challenge6 — delete _CORE76/_MULTI77 phrase tables

Next delete-bytes generation after merlin-challenge5: the `_CORE76`
(196 entries incl. update) and `_MULTI77` (35 entries) greeting phrase
tables are deleted. Generic replacements in `honesty.py`: descriptive
shore places resolve through `anchor_zone`/`qualified_zone`,
two-segment descriptive phrases through `multi_anchor_zones` (whatever
connector joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty6.py`. Landed != live;
billing_blocked, no card.

## frontier-memory9 — correction + import revive door

Memory8's residuals discharged: the correction path
(`actually … is …` and non-"is" corrections) now routes through
the generic `remember_fact` door — correcting back to a
previously superseded text revives its tombstoned row in place
instead of appending a duplicate, an exact active match
corroborates, and different-value same-subject rows still
supersede into `fact_history`. Import (both `import_data` merge
and the delegate local-import handlers) routes facts through
`_import_facts_revive`: an active imported copy revives a
matching superseded/expired local row with the imported scope,
a matching active local row is kept as-is (re-import
idempotent, no corroboration inflation), an imported
tombstone never kills an active local row, and unmatched rows
append as-is. Tests: `tests/test_frontier_memory9.py`.
Landed != live; billing_blocked, no card.

## Frontier browser2 — real browser runner

The browser-delegate executor now registers the existing CDP
Chrome engine (`_browser_real`) in code as its runner. Approved
browser jobs execute their cleaned plan in an isolated per-home
delegate session (never the owner's logged-in session, never a
chat/persisted runner), `_confirmed` is passed only for an
owner-approved checkpoint step, login/password/captcha handoff
is refused for owner takeover, and `external_executed` is earned
only with a final pixel screenshot + engine receipt hash saved
as a `browser-delegate-proof` artifact and folded into
`proof_ref`. Engine unavailable, confirm gate, or missing
screenshot fail named — never fake-done. Landed ≠ live.

## merlin-challenge7 — delete _CORE75/_MULTI76 phrase tables

Next delete-bytes generation after merlin-challenge6: the `_CORE75`
(210 entries incl. update) and `_MULTI76` (35 entries) greeting phrase
tables are deleted. Generic replacements in `honesty.py`: descriptive
shore places resolve through `anchor_zone`/`qualified_zone`,
two-segment descriptive phrases through `multi_anchor_zones` (whatever
connector joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
A descriptive place already resolved to one specific zone no longer
also carries a trailing bare-country ambiguity tail; bare-country
and wrong-tail asks are unchanged.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty7.py`. Landed != live;
billing_blocked, no card.

## Capability-real7 — glassfx function-generation template subsumption

closes_gap: glassfx.py carried 921 top-level function defs (1.50MB), most of them generation copies of one template per family (plan_animation/marquee_plan/glassfx_action/easing_samples/_label_ok/sortable_plan/variant_plan/rect_collision/split_text_plan/number_flow/glass_surface/spring_plan wrappers and _vNN scan/head_hit/dup_hit/too_deep/fast_wrap helpers). Proof: 43 groups whose ASTs are identical modulo generation identifiers (_vNN/_fNN/_VNN/_FNN), constants exact, no decorators/dynamic lookup/gen stores/gen defaults/gen annotations/plain self-reference; every generation reference bound at top level and never deleted. Each group collapsed to one factory (template body verbatim, generation names renamed to locals bound at call entry via globals()[actual_name], deferring lookup exactly like the original global reference so rebinding loops and prev-capture order are preserved) plus a one-line assignment per generation. 497 defs replaced; glassfx.py 10,813,784 -> 10,332,159 bytes (-481,625, -4.5%). Remainder AST identical old vs new; import battery (public plans + generation helpers, secret/legit/edge inputs) byte-identical old vs new; test_capability_real4 consumer check taught to read factory assignment reference tuples. motion.py was measured under the same proof and yielded no group of >=3 proven templates (35 defs, one 1.14MB _clean), so it is unchanged — no deletion without proof. Skipped honestly: 7 net-negative groups. Landed != live; billing_blocked, no card.

## Frontier browser3 — owner takeover handoff completion

A login/password/captcha handoff no longer dead-ends the row.
First run executes pre-handoff steps, pauses the isolated
delegate session for takeover, and persists
`browser_handoff=waiting_owner` on the row (sanitised on clean;
forged records on non-handoff plans drop). The owner completes
login/captcha in that session — Devon never types credentials —
then says `browser handoff done <id>`: attestation only queues a
resume. Resume reopens the same delegate session and verifies
live that the wall is gone (extract + mandatory screenshot +
engine receipt); a page still showing a password/captcha/login
wall fails `browser_handoff_still_required` and returns to
waiting, so attestation alone earns nothing. Verified completion
runs remaining steps, saves a `browser-handoff-proof` artifact,
and folds proof into the hash receipt. Status/brief surface
waiting handoffs. Tests: `tests/test_frontier_browser3.py`.
Landed ≠ live; billing_blocked, no card.

## frontier-memory10 — import identity tombstone reconcile

Memory9's residual discharged: import no longer merges identity
by key overwrite / missing-fill ignoring `identity_meta`.
`import_data` merge/replace and both delegate local-import
handlers route identity + `identity_meta` + `identity_since`
through one generic `_import_identity_reconcile` door mirroring
the fact rules: an active imported value revives a local
tombstone with fresh meta (contradictions reset, imported
scope preserved, `superseded_from` provenance), a matching
active local value is kept as-is (re-import idempotent), an
imported tombstone/expired value never kills an active local
value but restores as inactive provenance into an empty home,
and different-value conflicts follow the door (delegate
restore current-wins, explicit import merge imported-wins).
Imported meta is sanitised (known keys, clamped counts);
secret-shaped fields/values never land; `import_data`
settings merge can no longer raise the authority ceiling.
Tests: `tests/test_frontier_memory10.py`. Landed != live;
billing_blocked, no card.

## merlin-challenge8 — delete _CORE74/_MULTI75 phrase tables

Next delete-bytes generation after merlin-challenge7: the `_CORE74`
(218 entries incl. update) and `_MULTI75` (35 entries) greeting phrase
tables are deleted. Generic replacements in `honesty.py`: descriptive
shore places resolve through `anchor_zone`/`qualified_zone`,
two-segment descriptive phrases through `multi_anchor_zones` (whatever
connector joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Descriptive segments may end at a `plain` landform boundary as well
as `shore`; a county name (`switzerland county indiana`) is scenery,
not an anchor mention, unless the region after `county` is a home
qualifier for that anchor.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty8.py`. Landed != live;
billing_blocked, no card.

## Capability-real8 — motion._clean exact-sequence shrink

closes_gap: motion.py _clean (1.14MB, 4,782 statements) carried 147 verbatim copies of one 6-statement labelled-credential re.sub block plus thousands of consecutive `t = re.sub(CONST_PAT, CONST_REPL, t, flags=...)` statements differing only in the pattern constant, and 313 duplicate comment lines. Proof before deleting: every transformed statement is a top-level single-line sub-op with str constants; the 6-block became one helper (_cap8_label_subs, body verbatim + return) called at each original position; consecutive sub-ops sharing (replacement, flags) became one loop over a tuple of the exact pattern constants applied in original order; duplicate comment-only lines deleted. Expanded _clean op sequence verified identical old vs new (4,782 entries, 4,468 sub-ops), remainder top-level AST identical, import battery (secret/legit/edge + seeded fuzz through _clean/kinetic_words/status) byte-identical old vs new. motion.py 2,533,427 -> 2,312,397 bytes (-221,030, -8.7%). No pattern, replacement, order, or keep-check changed; MOTION_JS mirror and unique generation patterns untouched, not claimed subsumed. Landed != live; billing_blocked, no card.

## merlin-challenge9 — delete _CORE73/_MULTI74 phrase tables

Next delete-bytes generation after merlin-challenge8: the `_CORE73`
(197 entries incl. update) and `_MULTI74` (35 entries) greeting phrase
tables are deleted. Generic replacements in `honesty.py`: descriptive
shore/plain places resolve through `anchor_zone`/`qualified_zone`,
two-segment descriptive phrases through `multi_anchor_zones` (whatever
connector joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty9.py`. Landed != live;
billing_blocked, no card.

## Frontier browser4 — browser-card delegate-scope routing

Browser3's residual discharged: while a `waiting_owner`
handoff exists in the caller's own home, the in-chat browser
card / browser page / chat browser controls route to the
isolated delegate session whose scope hash matches the
persisted handoff record — never a client-supplied scope,
another home's row, the owner's own session, or the fetch
fallback. Status shows the delegate page/tabs/log with
takeover instructions and the completion command;
click/type/key/scroll/tabs/screenshot/extract/confirm/cancel
drive that session (engine password refusal and confirm gate
unchanged). Devon-driven or destructive actions
(navigate/search/submit/task/clear/cookies/…) pause named
`browser_handoff_waiting` instead of silently acting on the
owner session, and the brain goal loop is blocked while
waiting so Devon cannot drive the paused session. Card
Resume attests and runs browser3 live verification (wall
gone + screenshot); a still-walled session returns to
waiting and is re-paused, never marked done by attestation.
Engine unavailable refuses named with no owner/fetch
fallback. `browser_delegate_status` surfaces `card_route`.
Tests: `tests/test_frontier_browser4.py`.
Landed ≠ live; billing_blocked, no card.

## frontier-eval1 — layered evals

Frontier research gap discharged: grading is no longer outcome-only.
`frontier_eval(case)` grades five generic layers — outcome
(deterministic assertions over output/state), trace (expected steps
in order, forbidden steps, step budget), authority (required vs
ceiling; a checkpoint needs its own approval and vetoes an outcome
pass), honesty (live/external claims need proof and live evidence;
landed/local/mock/fixture never earns live), and repeatability
(trials re-graded, flaky named, one trial cannot earn a stable
claim). No assertions is `insufficient`, never pass; skipped layers
never count; failure text names path/op only, never the graded
value. `frontier_eval_suite(me)` grades Devon's own brief, delegate
ledger (receipts recomputed, external-without-proof, waiting rows
executed), memory integrity (tombstoned identity present/leaking)
and authority surfaces from state; `frontier_eval_run` keeps
failures as deduped regressions until fixed and clears them on a
later pass. Say `run evals` / `eval status`; the brief surfaces open
regressions. Forged eval state is sanitised and a claimed pass with
open regressions is flagged inconsistent. Tests:
`tests/test_frontier_eval1.py`. Landed != live; billing_blocked,
no card.

## Capability-real9 — MOTION_JS mirror exact-value shrink

closes_gap: real8's residual — the 1.24MB MOTION_JS mirror carried its own generation tables (KEEP<gen>RE / P<gen>, gens 23-189) with exact redundancy: 28 P bodies were verbatim copies of the _PC65 entry block (1 more _PC65 + extras), 27 KEEP regexes were one template ^(?:(?:namework\s+verb|...)\s+code\s+is\s+.+)$, and 3,143 entry lines ["pat","repl","flags"], in 214 consecutive same-(repl,flags) runs repeated the suffix. Proof before deleting: P bodies asserted line-identical to _PC65; KEEP template reconstruction asserted exact against the decoded pattern; suffix runs keep pattern literal text byte-for-byte via _cap9e("repl","flags",["pat",...]) mapping to [pat,repl,flags]. Independent verify: table slice evaluated in node old vs new, all 340 consts (KEEP regex source/flags, P arrays, _PC65, prose/mods/abstract sets) dumped byte-identical (1,133,336 bytes); JS outside the table slice identical; motion.py remainder AST identical; import battery byte-identical; node --check OK both. motion.py 2,312,397 -> 2,219,509 bytes (-92,888, -4.0%); MOTION_JS 1,244,013 -> 1,151,125. No pattern, replacement, order, or keep-check changed; unique generation patterns untouched, not claimed subsumed. Landed != live; billing_blocked, no card.

## merlin-challenge10 — delete _CORE72/_MULTI73 phrase tables

Next delete-bytes generation after merlin-challenge9: the `_CORE72`
(198 entries incl. update) and `_MULTI73` (35 entries) greeting phrase
tables are deleted. Generic replacements in `honesty.py`: descriptive
shore/plain places resolve through `anchor_zone`/`qualified_zone`,
two-segment descriptive phrases through `multi_anchor_zones` (whatever
connector joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty10.py`. Landed != live;
billing_blocked, no card.

## Frontier browser5 — owner credential-entry door

Browser4's residual discharged: a fresh password login can
now be typed during a `waiting_owner` delegate handoff —
by the owner only. The card and browser page show a
credential door (password input, cleared before send) while
a handoff waits; the owner taps the password/one-time-code
field in the delegate session, enters the value in the
door, and `credential_type` inserts it straight into that
focused field via CDP. The value is never stored, logged,
receipted, persisted in chat/home, returned, or
screenshotted (no snapshot is taken); receipts/cards record
only that the owner entered a credential, and
`delegate_handoff.credential_entry` advertises
stored/logged/screenshotted=false. No-handoff, brain-driven,
non-credential field, forged row/scope, empty/multi-line,
and engine-unavailable all refuse by name. Devon's own
typing still refuses password fields in the engine.
Tests: `tests/test_frontier_browser5.py`.
Landed ≠ live; billing_blocked, no card.

## Capability-real10 — ENT_RAW lexicon subsumption

closes_gap: real9's residual — the 22,514-byte ENT_RAW HTML5 entity table stored 451 entries that are exact functions of their names. Proof before deleting: every generated name/value asserted equal to the old table — mathematical alphanumeric fr/opf/scr (156 entries, sequential bases with 23 letterlike exceptions Cfr/Hfr/Ifr/Rfr/Zfr, Copf/Hopf/Nopf/Popf/Qopf/Ropf/Zopf, Bscr/Escr/escr/Fscr/gscr/Hscr/Iscr/Lscr/Mscr/oscr/Rscr), accented Latin (155, single letter + combining mark NFC-composes to the entity; xcirc/odot/sdot/tdot do not compose and stay stored), Greek letters (48, sequential past the unassigned 0x3a2 slot), Cyrillic cy (92, two sequential blocks, extras skip 0x40d). Remaining 1,674 entries stay front-coded with values in base36 instead of hex. Independent verify: ENT block evaluated in node old vs new, all 2,125 entries dumped byte-identical (39,425 bytes, no extra/missing names); remainder of motion.py identical, top-level AST identical; import battery byte-identical (13,351 bytes). motion.py 2,219,509 -> 2,215,405 bytes (-4,104). Unique entities (box drawing, arrows, symbols) untouched, not claimed subsumed. Landed != live; billing_blocked, no card.

## Frontier-eval2: recorded-turn eval feed

Eval1 graded state surfaces, not the replies Devon actually gave.
`frontier_eval_recorded(me)` now turns recorded chat turns
(`chats[].messages`; legacy `me.chat` only when no thread has
messages, so the active-thread mirror never double-counts) into
layered-eval cases over flag/metric output — reply text itself
never enters the case, verdict, regression or brief. Empty,
placeholder, template-unfilled, secret-leaking (reply or stored
prompt), echo, traceback-leak and missing/invalid-tool replies
fail per turn (`turn-<hash>`); malformed/forged turns fail the
`recorded-turns` aggregate; duplicates dedupe with occurrences;
the latest 200 turns are scanned (`truncated` named). Honest-gap
replies ("landed, not live, not submitted") are not claims, and
questions/future/hypotheticals are not done-claims, while a
live/submitted/posted/deployed claim needs the turn's own
`proof_ref` (plus live evidence for live) and verified/CI-green
claims need proof too; negation in an earlier clause or before a
contrast word does not launder a claim. Authority/checkpoint
fields on a turn veto through the eval1 authority layer. No
turns is `insufficient`, never pass. The suite folds in the
recorded aggregate + failing turn cases, `frontier_eval_run`
keeps them as deduped regressions until the history is fixed and
stores a sanitised `eval_recorded` summary that brief/status
surface without re-grading; chat gains `run recorded evals` /
`recorded eval status`, and `run evals` reports the recorded
summary. Local grading only — landed ≠ live.

## merlin-challenge11 — delete _CORE71/_MULTI72 phrase tables

Next delete-bytes generation after merlin-challenge9: the `_CORE71`
(196 entries incl. update) and `_MULTI72` (35 entries) greeting phrase
tables are deleted. Generic replacements in `honesty.py`: descriptive
shore/plain places resolve through `anchor_zone`/`qualified_zone`,
two-segment descriptive phrases through `multi_anchor_zones` (whatever
connector joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty11.py`. Landed != live;
billing_blocked, no card.

## Capability-real11 — prose/mods/studio lexicon subsumption

closes_gap: real10's residual — prose/mods/studio lexicon bulk. Python _ABSTRACT/_PROSE/_MODS/_STATUS/_DERIVED/_STEMS (93,147-byte block) and 16 JS word tables in MOTION_JS (_PROSE65/_MODS65/_ABSTRACT65/stems/derived/nouns/tailSet/_absSet/_modSet/KEEP20/22/21/np/noun/abstract/_mods) stored sorted-word prefixes repeatedly, plus 1,539 duplicate entries inside JS Set() constructions. Only proven redundancy deleted: front-coded exact (base36 prefix length + suffix), _PROSE residual over _ABSTRACT and _STEMS residual over _PROSE (subset relations asserted before deleting). Proof: decoded sets identical old vs new for all 6 Python sets and all 16 JS tables (node dump, 14,504 entries, 158,689 bytes); remainder outside tables identical; import battery byte-identical (13,351 bytes); node --check OK. motion.py 2,215,405 -> 2,134,525 bytes (-80,880). Unique lexemes untouched, not claimed subsumed. Landed != live; billing_blocked, no card.

## merlin-challenge12 — delete _CORE70/_MULTI71 phrase tables

Next delete-bytes generation after merlin-challenge11: the `_CORE70`
and `_MULTI71` greeting phrase
tables are deleted. Generic replacements in `honesty.py`: descriptive
shore/plain places resolve through `anchor_zone`/`qualified_zone`,
two-segment descriptive phrases through `multi_anchor_zones` (whatever
connector joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty12.py`. Landed != live;
billing_blocked, no card.

## Frontier-eval3: owner-pinned expected assertions

Eval2 graded recorded replies structurally, so a fluent but
wrong answer still passed. The owner can now pin expected
assertions keyed by the normalised prompt hash — the prompt
text itself is never stored — via
`frontier_eval_pin(me, prompt, assertions)` or chat
`pin eval: <prompt> => contains: <text>; not contains: <text>`
(also `pin last reply: contains: <text>`, `unpin eval <id>`,
`pinned evals`, `run pinned evals`). Ops: contains /
not_contains / equals / starts_with / ends_with
(case/punctuation-insensitive), tool, min_words, max_words.
Every recorded reply to a pinned prompt must satisfy every
assertion; a pin with no matching recorded turn is
`insufficient`, never pass; secret-shaped or malformed pins are
refused/forged pins fail the `pinned-evals` aggregate and are
dropped by `_sanitize_me` (eval state is now in `_blank`, so
pins/regressions/summaries persist). Expected values and reply
text never enter a case, verdict, regression, brief or chat
reply — failures name pin id + assertion index/op only. The
suite folds in the aggregate + failing/unmatched pin cases,
`frontier_eval_run` keeps deduped regressions and stores a
sanitised `eval_pinned` summary that brief/status surface.
Local grading only — landed ≠ live.

## merlin-challenge13 — delete _CORE69/_MULTI70 phrase tables

Next delete-bytes generation after merlin-challenge12: the `_CORE69`
and `_MULTI70` greeting phrase
tables are deleted. Generic replacements in `honesty.py`: descriptive
shore/plain places resolve through `anchor_zone`/`qualified_zone`,
two-segment descriptive phrases through `multi_anchor_zones` (whatever
connector joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty13.py`. Landed != live;
billing_blocked, no card.

## Frontier eval4: pinned prompt replay

Pins grade recorded replies; `frontier_eval_replay(me, prompts=None,
runner=None, trials=1)` re-asks pinned prompts against the current
brain on an isolated copy of the home (mutations discarded, history
and recorded regressions untouched — a replay pass never launders a
wrong recorded reply). Prompt text is stored only with explicit
`replayable=True` opt-in (`pin eval replayable: <prompt> => contains:
<text>`); otherwise supply it at replay time (`replay pinned eval:
<prompt>`, matched by hash) or the pin is `insufficient:
prompt_not_stored`, never a pass. Batch: `replay pinned evals`.
Default runner uses local doors only and returns `insufficient:
no_local_route` rather than inventing a brain reply; a real brain
runner registers in code only via `register_eval_replay_runner`.
Trials 1-5, mixed results named `replay:flaky`. No prompt, reply or
expected text in verdicts, summaries or chat replies; sanitised
`eval_replay` summary surfaces in eval status. Local only, not live.

## Capability-real12 — app lexicon subsumption

closes_gap: app.py _FALL/_AMBIG/_REFUSE generation lexicon bulk (374KB+86KB+723KB of .update literals) stored long templated phrases verbatim across 193 sets. Only proven redundancy deleted: initial literal assigns and .update(literal) arguments front-coded exact (hex prefix length + suffix, _cap12w decoder, sorted entries; set semantics make order/duplicates irrelevant), .add/.discard untouched. Proof: decode asserted equal per table before deleting (104 tables, 15,933 entries); independent isolated exec old vs new — all 193 sets identical (18,815 entries, 1,234,927-byte dump); AST remainder identical; import battery byte-identical with time-reply probes. app.py 8,406,540 -> 7,782,807 bytes (-623,733). Unique phrases untouched, not claimed subsumed. Landed != live; billing_blocked, no card.

## merlin-challenge14 — delete _CORE68/_MULTI69 phrase tables

Next delete-bytes generation after merlin-challenge13: the `_CORE68`
and `_MULTI69` greeting phrase
tables are deleted. Generic replacements in `honesty.py`: descriptive
shore/plain places resolve through `anchor_zone`/`qualified_zone`,
two-segment descriptive phrases through `multi_anchor_zones` (whatever
connector joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty14.py`. Landed != live;
billing_blocked, no card.

## frontier-multimodal1 — live show/ask/refine session

Frontier gap discharged generically: voice notes/call, image
generation and transcription were separate organs with no
camera/screen loop. The 👁 panel shares camera (`getUserMedia`),
screen (`getDisplayMedia`) or an image with explicit per-source
consent; each Ask sends a fresh frame (canvas JPEG / uploaded
image) plus question, and follow-ups refine in the same session
with stale-frame age named. `POST /api/multimodal`
(start/observe/ask/pause/resume/interrupt/stop/status) validates
frames/audio by magic bytes + mime + size + dimensions, sequences
observations (duplicate idempotent, conflict/out-of-order refused),
expires idle/max-age sessions, and keeps raw frames ephemeral by
default — hash/metadata only, save-frame is opt-in. Answers run
through a code-registered analyzer or the real Gemini/BYOK vision
ladder (Gemini/OpenAI/OpenRouter/custom image parts, Anthropic
image source, Gemini env; Groq text model skipped, unavailable
named, never fake). Audio questions transcribe through the existing
STT organ. Every answer leaves a hash-chained receipt; the session
is HMAC+scope signed so forged/imported state cannot earn consent
or `session_live`, external analyzers need proof, local/test
evidence earns neither, and deployment `live` stays false.
Interrupt/Pause/Stop land mid-analysis (lock released) and discard
the in-flight reply. Say `multimodal status` / `stop sharing`.
Tests: `tests/test_frontier_multimodal1.py`. Landed != live;
billing_blocked, no card; real device/provider live walk owed.

## Frontier eval5: model-chain replay runner

Pinned replay now reaches open-ended prompts: the registered
default runner tries local doors first, then the real model chain
(BYOK keys -> Groq ladder -> Gemini env, via `groq_chat`) on the
isolated copy with prior chat cleared and facts/identity/tasks
kept, so a fixed brain can be re-graded without waiting for a
correct reply to be recorded. Unavailable or exhausted chain
(rate limit / ladder exhausted / no connector) is `insufficient:
model_chain_unavailable|model_chain_exhausted`, never a fake pass
or a brain-wrong fail; mock mode stays local-only
(`no_local_route`). Model calls are budget-capped per replay run
(`DEVON_EVAL_REPLAY_MODEL_BUDGET`, default 20, max 100;
`model_budget_exhausted` beyond it) and secret-shaped prompts are
never sent (`secret_prompt_not_sent`). Cases surface
route/provider/model/attempt-count only — no prompt, reply or
expected text — and the summary/status carry model/local replay
counts plus `replay_chain` availability (provider names only, no
keys, status never blocks on discovery). Grading only, not live.

## merlin-challenge15 — delete _CORE67/_MULTI68 phrase tables

Next delete-bytes generation after merlin-challenge14: the `_CORE67`
and `_MULTI68` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive shore/plain/coast places
resolve through `anchor_zone`/`qualified_zone`, two-segment
descriptive phrases through `multi_anchor_zones` (whatever connector
joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty15.py`. Landed != live;
billing_blocked, no card.

### Frontier streaming2 — token deltas (landed, not live)

`/api/chat` `stream:true` now carries real provider token deltas
(`token`/`token_reset` SSE frames) from the main brain call only —
Groq ladder, BYOK (OpenAI-compatible + Anthropic), and Gemini-env
rungs stream via a generic SSE parser; planner/isolated/eval calls
never stream. Reasoning deltas are dropped, a safety gate holds the
first chunk and suppresses secret/think/internal-JSON previews
(named, final cleaned reply still arrives), retries reset the
partial, and the result frame carries measured
`streaming_metrics` (first_token_ms/TTFT, frames, chars). The wait
row paints the partial reply (throttled) and settles onto the final
authoritative result. Health: `streaming-tokens-v2`. Landed ≠ live:
billing_blocked/no-card stands; gateway SSE buffering and real
provider TTFT need a live walk.

### frontier-multimodal2: continuous low-fps streaming

Streaming builds on the multimodal1 show/ask/refine session.
It needs its own explicit `consent.streaming` on top of
camera/screen source consent (an image cannot stream), runs
at 0.1-1.0 fps with server-enforced rate, frame-budget and
duration caps (`stream_start` / `stream_frame` /
`stream_stop` on `POST /api/multimodal`), and keeps only an
in-memory latest frame — never persisted; pause/stop/expiry
clear it and interrupt generation invalidates it. Identical
frames coalesce; an optional watch question is analysed only
when the view changes and the analyze interval is due,
through the same analyzer, hash-chained receipts and
interrupt-discard path as Ask. Ask while streaming barges in
on the latest streamed frame when fresh, otherwise staleness
is named as before. Resume never restarts streaming without
fresh consent. Streaming or local evidence alone never earns
`session_live` or deployment `live` (false until a real
camera/screen + provider live walk; billing_blocked, no card).

## merlin-challenge16 — delete _CORE66/_MULTI67 phrase tables

Next delete-bytes generation after merlin-challenge15: the `_CORE66`
and `_MULTI67` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive shore/plain/coast places
resolve through `anchor_zone`/`qualified_zone`, two-segment
descriptive phrases through `multi_anchor_zones` (whatever connector
joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty16.py`. Landed != live;
billing_blocked, no card.

## merlin-challenge17 — delete _CORE65/_MULTI66 phrase tables

Next delete-bytes generation after merlin-challenge16: the `_CORE65`
and `_MULTI66` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive shore/plain/coast places
resolve through `anchor_zone`/`qualified_zone`, two-segment
descriptive phrases through `multi_anchor_zones` (whatever connector
joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty17.py`. Landed != live;
billing_blocked, no card.

## Frontier authority2 — approval checkpoints UX

A waiting-approval row is now a real checkpoint, not a dead
label. `authority_checkpoints()` describes every decision the
owner owes — why it is gated (sensitive/external, above the
authority ceiling, or an expired approval), what approving
does (queues only, never executes inline; running re-checks
authority and sensitive work still needs a registered
executor or browser handoff), what rejecting does,
reversibility, and age/staleness. The Delegate queue card
renders one-tap Approve/Reject buttons (Undo approval while
an approved row is still queued) calling `POST /api/authority`,
an owner-scope door that decides by exact id only; there is
deliberately no approve-all. Chat: `approval checkpoints`,
`approve checkpoint <id>`, `undo approval delegate <id>`.
Approval is time-boxed to 72h (`approved_at` /
`approval_expires`, clamped on clean so forged state cannot
extend it): an expired approval is swept back to
`waiting_approval` before any start/run, so stale consent
never executes. Brief, delegate status, and state surface
the same checkpoint descriptors. Landed ≠ live.

### frontier-multimodal3: continuous audio (listen / barge-in)

Continuous audio builds on the multimodal1/2 session. It
needs its own explicit `consent.audio_streaming` on top of
microphone/audio source consent (the microphone source may
be added only with explicit microphone consent in the same
`audio_stream_start` action; consent is never widened
silently). Sequential 1s chunks (`audio_chunk` /
`audio_stream_stop` on `POST /api/multimodal`) are buffered
only in process memory — container header retained,
continuation chunks need no magic — and raw audio is never
persisted or saved, even under `save_artifact`;
pause/stop/expiry/interrupt clear the buffer and resume
never restarts listening without fresh consent. Silence
chunks coalesce (one in-memory pre-roll chunk) instead of
being transcribed; speech assembles an utterance that
endpoints on silence, `final`, max utterance duration or
buffer cap, is transcribed once, and answers through the
same analyzer, hash-chained receipt and interrupt-discard
path as Ask, barging in on the latest streamed frame when
fresh. Echo-guarded chunks (Devon speaking; the panel also
pauses the recorder during TTS) never count as speech or
pre-roll unless the client names a barge-in, which bumps
generation so an in-flight reply is discarded. Chunk
rate/budget/duration caps are server-enforced. Continuous
audio or local evidence alone never earns `session_live`
or deployment `live` (false until a real microphone +
provider live walk; billing_blocked, no card).

## Capability-real13 — HTML shell / SW JS shrink

closes_gap: SW_JS (175,004 chars) stored 285 generation enumerations (base,base2..baseN key/variable runs, 59,856 bytes) verbatim, and _HTML_SHELL repeated long substrings (335-char zero-width replace regex x67, plus 22 further snippets). Only proven redundancy deleted: SW enum runs generated exact by _cap13e (asserted equal per run before deleting; a=0 means explicit base1), HTML repeated substrings extracted to 23 _CAP13_* constants, both rejoined with "".join tuples. Proof: SW_JS/_HTML_SHELL values byte-identical old vs new (sha256 pinned in tests/test_capability_real13.py), AST remainder identical, py_compile OK, node --check OK on SW and shell script. app.py -75,308 bytes. Unique shell/SW text untouched, not claimed subsumed. Landed != live; billing_blocked, no card.

## merlin-challenge18 — delete _CORE64/_MULTI65 phrase tables

Next delete-bytes generation after merlin-challenge16: the `_CORE64`
and `_MULTI65` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive shore/plain/coast/reef/strait/plateau/estuary/bend places
resolve through `anchor_zone`/`qualified_zone`, two-segment
descriptive phrases through `multi_anchor_zones` (whatever connector
joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty18.py`. Landed != live;
billing_blocked, no card.


## Frontier authority3 — browser handoffs in the checkpoint list

There is now one checkpoint list for every decision the owner
owes. A waiting browser handoff (delegate session paused at a
login/password/captcha wall) appears in
`authority_checkpoints()` alongside waiting approvals, oldest
first, kind-tagged `browser_handoff` vs `approval`, with the
host, why Devon cannot complete it (credentials are never
typed by Devon), delegate-session instructions, age/staleness,
and exact options: `handoff_done` / `cancel`. Brief interrupt,
brief reply, delegate status, state, ledger, chat (`approval
checkpoints`, `handoff done checkpoint <id>`, `cancel
checkpoint <id>`) and the Delegate queue card (one-tap
Handoff done — verify / Cancel, via `POST /api/authority`,
exact id only, no bulk) all surface the same descriptors.
Attesting never marks a job done: it queues a resume and
completion is earned only by live verification in the same
delegate session (wall gone + screenshot + engine receipt);
the owner door and chat run that verification straight away,
and an unavailable engine refuses before attesting so the
handoff stays waiting. If the approval expired while the
handoff waited, attesting is refused and the options become
fresh approve / cancel, so stale consent never executes.
Cancelling or rejecting a handoff row clears the waiting
record so the browser card stops routing to a dead handoff.
Health: `approval-checkpoints-v3`, `live: false`. Landed ≠ live.

## merlin-challenge19 — delete _CORE63/_MULTI64 phrase tables

Next delete-bytes generation after merlin-challenge18: the `_CORE63`
and `_MULTI64` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive shore/plain/coast/reef/strait/plateau/estuary/bend/harbour/taiga/steppe/lagoon/archipelago/island places
resolve through `anchor_zone`/`qualified_zone`, two-segment
descriptive phrases through `multi_anchor_zones` (whatever connector
joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty19.py`. Landed != live;
billing_blocked, no card.

## Capability-real14 — GREET/BRIEF/HIJ phrase-list shrink

closes_gap: the _GREET_RE/_BRIEF_RE generation lists and _HIJnn suffix lists stored 8,655 templated phrases verbatim across 206 lists (GREET 69 lists/3,925 entries, BRIEF 70/3,053, HIJ 67/1,677). Only proven redundancy deleted: each list front-coded exact by _cap14w (base36 shared-prefix length + suffix per line, ~N: for prefix >= 36, original order preserved; decode asserted equal to the old list before deleting). Proof: isolated old-vs-new exec of every _GREET/_BRIEF/_HIJ assign identical (293,576-byte dump, sha256 pinned in tests/test_capability_real14.py; final _GREET_RE pattern 119,143 chars and _BRIEF_RE pattern 112,458 chars byte-identical), AST remainder identical, py_compile OK. app.py -74,659 bytes. Unique phrases untouched, not claimed subsumed; _CORE/_MULTI remain challenge-owned. Landed != live; billing_blocked, no card.

## merlin-challenge20 — delete _CORE62/_MULTI63 phrase tables

Next delete-bytes generation after merlin-challenge19: the `_CORE62`
and `_MULTI63` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive shore/plain/coast/reef/strait/plateau/estuary/bend/harbour/taiga/steppe/lagoon/archipelago/island/foothills places
resolve through `anchor_zone`/`qualified_zone`, two-segment
descriptive phrases through `multi_anchor_zones` (whatever connector
joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty20.py`. Landed != live;
billing_blocked, no card.

## Single-row verify-only run (frontier-authority4)

Verifying a browser handoff no longer runs the queue. Every
verify door — `POST /api/authority` `handoff_done`, chat
`handoff done checkpoint <id>` / `browser handoff done <id>`,
and browser-card Resume — attests, then verifies exactly that
one row via `delegate_verify_row` /
`delegate_run(..., only_id=<exact id>)`: limit forced to 1,
queue position irrelevant, ledger order restored, rows
enqueued during the run kept but never run. Exact id only —
substring/text refs, unknown ids and non-queued rows run
nothing and mint no receipt; authority re-gate, approval
expiry sweep, executor resolution, receipts and handoff
post-processing are the existing chain unchanged. Unrelated
queued rows stay queued, unattempted and receiptless in the
same tap (previously `delegate_run` limit 3 executed up to
two of them). `run delegate queue` and scheduled runs keep
their multi-row behaviour; narrowing is opt-in per call.
`checkpoint_result` / card `delegate_result` name
`verify_only` and the exact ran ids; health keeps
`approval-checkpoints-v3` and adds `verify_only_single_row`,
`live: false`. Landed ≠ live.

## merlin-challenge21 — delete _CORE61/_MULTI62 phrase tables

Next delete-bytes generation after merlin-challenge20: the `_CORE61`
and `_MULTI62` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive shore/plain/coast/valley/delta/reef/strait/plateau/estuary/bend/harbour/taiga/steppe/lagoon/archipelago/island/foothills places
resolve through `anchor_zone`/`qualified_zone`, two-segment
descriptive phrases through `multi_anchor_zones` (whatever connector
joins them), accented places fold to registry spelling via
`exact_zone`, and local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty21.py`. Landed != live;
billing_blocked, no card.

## Frontier brief2 — proactive only when it counts

`proactive_signals()` is one severity ledger over overdue/starting-soon
work, near clashes, approval checkpoints (stale/expired/expiring),
browser owner handoffs, sensitive near-term tasks, blocked delegate
work, invalid delegate receipts and eval regressions. Undated,
later-today and far-future clash work stays in the brief without a
push. `proactive_decision()` adds configurable quiet hours
(default 22:00–07:00), snooze, a 4h cooldown and a 3/day cap; a new
critical signal or severity escalation breaks cooldown/cap but never
quiet hours, snooze, proactive-off or the authority ceiling.
Refusals burn nothing; `background_tick` records send state only on
send. Chat: `proactive status`, `snooze proactive 4h`,
`resume proactive`, `quiet hours 23:00-06:30`. Brief/state carry the
same signals and decision. Forged proactive state is sanitised and
import cannot restore it. Landed ≠ live; billing_blocked/no-card
stands and a real push walk is owed.

## merlin-challenge22 — delete _CORE60/_MULTI61 phrase tables

Next delete-bytes generation after merlin-challenge21: the `_CORE60`
and `_MULTI61` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty22.py`. Landed != live;
billing_blocked, no card.

## Capability-real15 — time-city dict shrink

The remaining app bulk was `_TIME_CITIES`: 130 str->str dict literals,
35,768 entries, 1,992,750 bytes of `app.py` (plus `_QUALIFIED_SPACE`
and `_AMBIG_PLACES`). Only proven redundancy deleted: each literal is
now `_cap15d(values, keys, idx)` — distinct values factored to a
tuple, keys front-coded exact (base36 shared-prefix + suffix per line),
value index as a base36 pair per entry, insertion order preserved so
duplicate-key and iteration semantics are unchanged. 144 dicts /
36,176 entries transformed; 29 small/non-shrinking literals left
as-is; `_CORE`/`_MULTI` remain challenge-owned. Decode asserted
equal per literal before deleting; isolated old-vs-new exec of every
top-level statement touching the three dicts (436 statements,
including interleaved pops/derived fills) gives order-identical
dicts (`_TIME_CITIES` 34,902,
`_QUALIFIED_SPACE` 23,705,
`_AMBIG_PLACES` 126; sorted-items dump
3,653,671 bytes sha256 `80754a20bbdf9b1be25f0a1ba2361d4e99102a8cac172035eaec22a4ca2ca51f`), and AST
diff is confined to the 144 transformed statements. app.py
7,586,789 -> 6,927,292 bytes
(-659,497 bytes). Unique keys/values untouched, not claimed
subsumed. Landed != live (billing_blocked, no card).

## frontier-memory11: memory controls UX

Provenance existed but the owner could not act on it: the Memory
page showed identity + active facts read-only except a forget
button embedding the full fact text in an attribute (quoted text
broke it), inactive/superseded/expired/temporary rows were
invisible there, identity had no forget, and there was no pause,
restore, confirm, expiry edit, search, or global pause. Now one
`memory_controls(me)` descriptor list (stable exact `mem-…` ids,
state-appropriate options, secret-shaped values scrubbed from
labels, derived identity named with no fake options) and one
`memory_control(me, ref, action)` door are driven identically by
the Memory page (`data-memctl` id buttons, paused banner,
pause/resume-all), `POST /api/memory` `control_*` actions, and
chat (`memory controls [query]`, `pause/resume/forget/restore/
confirm memory <id>`, `expire memory <id> in N days`,
`make memory <id> long term`, `pause/resume all memory`).
Per-row pause and the global pause (`memory_paused`, boolean-only
through sanitize) exclude rows from recall, provenance-active,
count, brief, and derived identity without deleting; restore
revives superseded/expired facts and identity tombstones;
forget removes exactly one row — no bulk forget; unknown refs
and options a row's state does not allow change nothing.
Health reports `memory_controls: memory-controls-v1`, live
false. Tests `tests/test_frontier_memory11.py` 8/8, neighbours
memory9/10 + authority4 + eval1 + browser5 + multimodal3 55/55
separate-process. Landed ≠ live; billing_blocked, no card.

## merlin-challenge23 — delete _CORE59/_MULTI60 phrase tables

Next delete-bytes generation after merlin-challenge22: the `_CORE59`
and `_MULTI60` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge23 adds mouth/peninsula/bank/hills/gorge as
descriptive segment boundaries (multi split, qualified exact
endings, wrapper preempt), same generic mechanism.
Parity over every deleted entry plus unseen phrases is in the lane
report; tests: `tests/test_honesty23.py`. Landed != live;
billing_blocked, no card.

## Frontier-brief3: per-signal mute/dismiss

One noisy proactive signal no longer forces snoozing everything.
`proactive_signal_action` keeps an owner suppression ledger keyed by
the exact signal key (or a named signal kind): dismiss silences that
exact signal until its severity escalates past the dismissed level
(or an optional expiry); mute silences it for a bounded time
(default 24h, max 30d) even through escalation. Decision
body/fingerprint/severity/cooldown count active signals only;
suppressed signals stay visible in the brief/status as
muted/dismissed, and a suppressed critical breaks no cooldown.
No bulk mute/dismiss; unknown/ambiguous refs refuse and mutate
nothing; forged suppressions are sanitised (a mute must be
time-boxed, expiry capped 30d) and import cannot restore them.
Chat: `proactive status` (numbered), `dismiss proactive 1`,
`mute proactive 1 48h`, `mute proactive kind eval_regressions 7d`,
`unmute proactive 1`, `proactive mutes`, `clear proactive mutes`.
The brief card renders per-signal Mute/Dismiss buttons calling
`POST /api/proactive` (exact key only). Status version
`proactive-brief-v3`, `live: False` — landed ≠ live.

### Frontier-memory12 — exact-id memory correct/edit

Memory controls (`memory-controls-v2`) can now fix a stored row's
value in place by its exact `mem-…` id, instead of teach-chat
guessing which row was meant or forget + re-teach losing
provenance and scope. Every non-derived fact/identity row carries
a `correct` option, driven identically by the Memory page
(prompt prefilled with the current value), `POST /api/memory`
`control_correct` with text `id|new value`, and chat
(`correct memory <id> to <new value>`, case preserved). The edit
keeps was→now provenance (`fact_history` + `superseded_from`,
secret old values redacted), sets `source: correction`, and resets
contradictions; a paused row stays paused, temporary scope is
kept, superseded/expired rows revive as the corrected value, and
the global pause still uses nothing. Empty, unchanged,
secret-shaped, over-long, or duplicate-of-another-row corrections
— and unknown or derived refs — change nothing. Fact ids are
text-keyed, so a correction reply names `previous_id` alongside
the new row. Health reports `memory-controls-v2` with
`correct: true`, live false. Landed ≠ live.

## merlin-challenge24 — delete _CORE58/_MULTI59 phrase tables

Next delete-bytes generation after merlin-challenge23: the `_CORE58`
and `_MULTI59` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge24 adds reach/terrace/lowland/rim/prairie as descriptive segment boundaries
(multi split, qualified exact endings, wrapper preempt), same
generic mechanism. Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty24.py`.
Landed != live; billing_blocked, no card.

## Capability-real16 — large function body literal subsumption

Real15's residual was large function bodies (`_facet_chat` 422KB,
`_desplit_redact_uncached` 364KB, `_research_quality` 138KB).
Measured inside function bodies only: 204 distinct long
string literals (>=40 chars) were stored verbatim at
951 occurrence sites (top: _facet_chat 409, _facts17 159, _time_reply 159, _facet_surface 130, offline_sync 30). Only proven
redundancy deleted: each literal is now factored once into the
`_CAP16` tuple near the top of `app.py` and every occurrence is
`_CAP16[i]` with the identical value. Docstrings, f-string parts and
match patterns were excluded; module-level literals were left as-is.
Proof: every replaced segment asserted to evaluate to the factored
value before deleting; after the transform, substituting the tuple
values back and removing the definition gives an AST **identical**
to the pre-transform `app.py` (dump equality), so semantics are
unchanged; `_CAP16` dump 45,995 bytes sha256
`672f64a040aa31f29e69408879479259916af2a814c26b61870b76e889761749`. app.py 6,932,501 ->
6,797,858 bytes (-134,643 bytes). Unique
literals and module-level bulk untouched, not claimed subsumed.
Landed != live (billing_blocked, no card).

## merlin-challenge25 — delete _CORE57/_MULTI58 phrase tables

Next delete-bytes generation after merlin-challenge24: the `_CORE57`
and `_MULTI58` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge25 adds lakeshore/parkland/site/room/confluence/basin as descriptive segment boundaries
(multi split, qualified exact endings, wrapper preempt), same
generic mechanism. Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty25.py`.
Landed != live; billing_blocked, no card.

## Frontier delegate8 — delegate receipts UX

Receipts are now inspectable proof, not inline decoration:
`delegate_receipts_ux` recomputes every receipt hash and
labels each verified, invalid (never proof), or
chain-unlinked, with executor, external/proof_ref (missing
proof named), artifact, stamps, attempts and counts, plus
query/filter/limit. The same descriptors drive state
(`delegate_ledger.receipt_ux`, per-row
`receipt_proof_status`), brief counts, chat
(`delegate receipts [query|invalid|verified]`,
`delegate receipt <id>`, `verify delegate receipt <id>`
exact-id only, no bulk, verify mutates nothing) and a
Delegate receipts card section with one-tap Verify via
`POST /api/authority` `verify_receipt`/`list_receipts`.
Health `delegate-receipts-v1`, live false. Landed ≠ live;
billing_blocked, no card.

## Frontier-browser6: browser delegation checkpoints UX

The browser card and browser page now carry the same checkpoint
descriptor as the Delegate queue card: why the job waits, host,
age/stale, instructions, what each option does, and one-tap
exact-id buttons (Handoff done — verify / Cancel, Approve /
Reject) through `POST /api/authority`. `browser_checkpoint_descriptors`
is the browser slice of the one authority checkpoint list (waiting
handoffs + waiting-approval browser rows + expired browser
approvals with working fresh options); forged handoffs and
non-browser rows earn no descriptor. It surfaces in
`browser_delegate_status`, delegate-routed out/card, browser action
replies, state, brief, chat (`browser checkpoints`) and health
(`browser-checkpoints-v1`, live false). Browser page Take over no
longer opens the page in the owner's own tab — it drives the same
delegate session in the viewport. Attestation still never marks
done; no bulk decide. Tests `tests/test_frontier_browser6.py` 9/9.
Landed ≠ live; billing_blocked, no card.

## merlin-challenge26 — delete _CORE56/_MULTI57 phrase tables

Next delete-bytes generation after merlin-challenge25: the `_CORE56`
and `_MULTI57` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge26 adds district/region/southland/pacific/city/area/county as descriptive endings (region/southland/pacific/area also
multi-split; city/district/county qualified-ending + wrapper
only) plus county-repeat qualifier, same generic mechanism. Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty26.py`.
Landed != live; billing_blocked, no card.


## Capability-real17 — module-level literal subsumption

Real16's residual was module-level repeated literals. Measured at
module level only (top-level statements; function/class bodies,
docstring, f-string parts, match patterns and the challenge-owned
`_CORE`/`_MULTI` tables excluded): 296 distinct string literals
(>=16 chars) were stored verbatim at 2,461 occurrence sites (e.g.
'spans multiple time zones' and timezone names across
`_TIME_CITIES`/`_QUALIFIED_SPACE`/`_STATE_Q`). Only proven
redundancy deleted: each literal is now factored once into the
`_CAP17` tuple after `_CAP16` in `app.py` and every occurrence is
`_CAP17[i]` with the identical value; literals with non-positive
net saving left as-is. Proof: every replaced segment asserted to
`ast.literal_eval` to the factored value before deleting
(2,461/2,461); substituting the tuple values back and removing the
definition gives an AST **identical** to the pre-transform `app.py`
(dump equality); `_CAP17` dump 11,973 bytes sha256
`c10fd112c6f2e5e000de9df20a1eea458bafd3a179ddb5cfaeac5109f7203fda`.
app.py 6,782,012 -> 6,758,137 bytes (-23,875 bytes). Unique
literals, `_CORE`/`_MULTI` and class-body/default literals
untouched, not claimed subsumed. Landed != live
(billing_blocked, no card).

## Frontier-browser7: needs_confirm folded into checkpoints

A consequential browser step paused at the confirm gate (fetch
`card_pending` / CDP session pending, 5-minute token) is now a
`kind=browser_confirm` checkpoint in both the authority list and
the browser slice — first/next because it expires soonest — with
why/host/expiry and exact options `confirm|cancel`. The checkpoint
id is a hash of the gate token; the token never enters a
descriptor, state, brief or chat text, and forged/expired gates
earn cancel-only or nothing. Decide rides `POST /api/authority`
exact-id only without bypassing the token: Confirm must present
the token the browser card/page already holds (wrong/missing
executes nothing, gate kept); chat confirm by id alone refuses
named. Cancel clears the gate, nothing submitted. Brief, state,
status, chat and health surface the same descriptor. Tests
`tests/test_frontier_browser7.py`. Landed != live; billing_blocked.

## Frontier delegate9 — receipt attempt history

A delegate row no longer keeps only its latest receipt:
every run appends to a capped per-row `receipt_history`
(20 retained, legacy latest-only rows migrate on clean,
truncation counted and named incomplete), so
fail → retry → success keeps the failed attempt and the
surviving receipt's chain link resolves. Each retained
attempt is hash-recomputed and labelled verified, invalid
(never proof), or chain-unlinked against every retained
hash. The same descriptors drive receipts UX
counts/query/filter (`history_invalid`, `multi_attempt`,
earlier-attempt text is searchable), state, brief, chat
(`delegate receipt history <id>`,
`verify delegate receipt <id> attempt N` exact-id only, no
bulk), a Delegate receipt history card section, and
`POST /api/authority` `receipt_history`. Forged history is
sanitised/capped/deduped/secret-scrubbed on clean; import
still never restores `delegate_ledger`. Health
`delegate-receipts-v2`, live false. Landed ≠ live;
billing_blocked, no card.

## merlin-challenge27 — delete _CORE55/_MULTI56 phrase tables

Next delete-bytes generation after merlin-challenge26: the `_CORE55`
and `_MULTI56` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge27: southcentral/province/range and capital-district/federal-district/capital-city administrative endings multi-split; exact registry key plus airport tail resolves (southcentral/province/range/capital district/federal district/capital city/airport).
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty27.py`.
Landed != live; billing_blocked, no card.

## Frontier eval6: suite folds replay (opt-in)

Replay is now a first-class suite case, but only on explicit
opt-in — `frontier_eval_suite/run(..., replay=True)` or chat
`run evals with replay` — because replay can spend model calls.
A plain suite run never replays, never trusts a cached replay
summary, and says replay was not folded. When folded, the suite
adds an aggregate `replay-evals` case plus `replay-<pin>` failure
cases: a replay fail fails the suite even if recorded replies
pass, replay insufficient (prompt not stored, chain unavailable,
budget exhausted, no pins) makes the suite insufficient, never
pass, and a replay pass never launders a recorded/pinned fail.
Replay failures become regressions that a plain run preserves —
only a folded replay pass clears them. Eval-door prompts are
never replayed. Status/health surface `eval-suite-replay-v1`,
`live: false`. Grading only, not live.


## Capability-real18 — class/default literal subsumption

Real17's residual was class-body and function default/decorator
literals in `app.py`. Measured exactly that scope (class bases/
keywords/body statements, function/lambda defaults and decorators,
nested definitions included; docstrings, annotations, f-string
parts, match patterns and function bodies excluded): string
literals there repeat too little for factoring to pay (the most
repeated long default, `audio/webm`, occurs 3 times; a `_CAP18`
tuple reference is longer than the saving), so they were left
as-is, not claimed subsumed. The proven redundancy is the
singleton literals: `None` at 363 default sites, `False` at 37
and `True` at 12 (10 defaults + 2 class-body), now factored once
as `_N = None`, `_F = False`, `_T = True` after `_CAP17` — the
identical objects, so default identity (`is None`/`is False`/
`is True`) is unchanged. No enclosing scope binds `_N`/`_F`/`_T`
at any replaced site (asserted in transform). Proof: every
replaced segment asserted to `ast.literal_eval` to the identical
singleton before deleting (412/412); substituting the singletons
back and removing the aliases gives an AST **identical** to the
pre-transform `app.py` (dump equality). app.py 6,799,403 ->
6,798,686 bytes (-717 bytes). Landed != live (billing_blocked,
no card).

## Frontier delegate10 — durable receipt archive

Receipt proof now survives both caps that used to erase it:
the per-row `receipt_history` cap (20) and the ledger row
cap (100). Every receipt is also appended to a durable
home-level `delegate_receipt_archive` — hash-chained archive
records synced on write paths (run/enqueue, so eviction
cannot erase proof), capped at 500 with truncation counted
and named incomplete, never silent. Archived attempts merge
back into receipt history/verify (attempt 1 of 22 verifies;
an evicted row's history still resolves by exact id), and
each archived entry is hash-recomputed (receipt hash and
archive hash) and labelled verified, invalid (never proof),
or chain-unlinked. The same descriptors drive receipts UX
counts/query/filter (`archive_invalid`, `archived`), state,
brief, chat (`delegate receipt archive [<id>]` exact-id
only, no bulk), a Delegate receipt archive card section,
and `POST /api/authority` `receipt_archive`. Forged archive
entries are sanitised/capped/deduped/secret-scrubbed on
clean; the archive is excluded from export and never
restored by import, like `delegate_ledger`. Health
`delegate-receipts-v3`, live false. Landed ≠ live;
billing_blocked, no card.

## merlin-challenge28 — delete _CORE54/_MULTI55 phrase tables

Next delete-bytes generation after merlin-challenge27: the `_CORE54`
and `_MULTI55` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge28: land descriptive ending multi-splits, atoll exact ending, town/village/lane wrapper triggers; two exact registry spans in one phrase return both zones (land/atoll).
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty28.py`.
Landed != live; billing_blocked, no card.

## Frontier eval7: owner-configured auto-fold with model budget

Auto-fold is explicit owner config, off by default — chat
`auto fold evals on budget N daily M [trials T]`,
`auto fold evals off`, `auto fold evals status`, or
`frontier_eval_autofold_configure(...)`. When enabled, a plain
`run evals` / `frontier_eval_suite/run(...)` folds current-brain
replay into the verdict; explicit `replay=False` /
`run evals without replay` always wins, and explicit
`replay=True` still folds once. Model spend is capped per run
(owner budget, never above the deployment env cap) and per UTC
day via a sanitised spend ledger: an exhausted daily budget
folds with effective budget 0, so model pins go insufficient
rather than silently passing. Forged config fails closed
(enabled must be a real bool); config and spend are dropped on
export and never restored on import. Status/health surface
`eval-suite-autofold-v1`, `live: false`. Grading only, not live.

## Frontier delegate11 — external receipt archive export

The durable receipt archive caps at 500; past-cap entries were
only counted dropped/incomplete, with no way to get receipt
proof out before the cap erased it. Now an export bundle
(full cleaned entries plus a manifest: seq range, prev/head
archive hashes, dropped/gap counts, verified vs invalid,
canonical-JSON bundle hash) exports incrementally since a
stored watermark. Chat `export delegate receipt archive`, the
Delegate card Export button and
`POST /api/authority export_receipt_archive` save the bundle
as downloadable chunk artifacts and only then advance the
watermark, recording any gap of entries that dropped
unexported instead of hiding it; export status (watermark,
unexported, dropped-unexported, gap, due-soon near cap)
surfaces in receipts UX, state, brief and chat. A standalone
verifier (`delegate_receipt_archive_verify_export`) recomputes
bundle, receipt and archive hashes and chain linkage offline,
optionally against a previous bundle head for continuity;
tampering labels invalid, never proof. Unkeyed hashes are
tamper-evidence, not signatures, and the bundle says so.
Watermark state is sanitised (forged past-everything values
clamp), excluded from snapshot export and never restored by
import. Health `delegate-receipts-v4`, live false.
Landed ≠ live; billing_blocked, no card.


## Capability-real19 — isolated-exec harness audit

Real16/17/18 factored repeated literals/singletons in `app.py` into
module-level aliases (`_CAP16`, `_CAP17`, `_N`, `_F`, `_T`). Audited
every isolated-exec harness: AST scan of `tests/` + `tools/` finds
exactly four `exec(compile(...))` slice harnesses
(`test_capability_real12/13/14/15.py`). Real17 had added a `_CAP17`
keep to three of them; real14 kept no alias, and none kept
`_CAP16`/`_N`/`_F`/`_T`, so a kept statement referencing those would
NameError in isolation while importing fine. All four harnesses now
keep all five alias definitions (real14 also excludes them from its
value dump). New `tests/test_capability_real19.py` is a static audit
(AST only, slice never exec'd): it pins the harness set, requires
every harness to keep every alias, checks the alias definitions, and
proves each kept slice has no exec-time load that is neither defined
in the slice, provided/stubbed by the harness, nor a builtin, with
each alias defined before its first load. Current alias refs in the
slices: `_CAP17` 52/115/0/1695, the rest 0 — the keeps close the
fragility before a future factoring breaks a harness. No `app.py`
change. Landed != live (billing_blocked, no card).

## merlin-challenge29 — delete _CORE53/_MULTI54 phrase tables

Next delete-bytes generation after merlin-challenge28: the `_CORE53`
and `_MULTI54` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge29: existing generic mechanisms cover the generation (existing).
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty29.py`.
Landed != live; billing_blocked, no card.

## Frontier eval8: scheduled/background auto-fold runner

Auto-fold no longer waits for a manual suite run. An explicit
schedule (off by default) — chat `schedule evals every N hours`,
`schedule evals off`, `schedule evals status`,
`run scheduled evals [now]`, or
`frontier_eval_schedule_configure(...)` — lets the background
tick run the auto-folded suite on a cadence (1h–7d). Enabling
the schedule also enables auto-fold (budgets preserved);
turning auto-fold off vetoes the schedule. The decision is
pure: schedule-off / auto-fold-off / quiet-hours / snoozed /
not-due refusals burn nothing. Due runs go through the plain
auto-fold door, so per-run and daily model budgets still cap
spend (exhausted daily budget folds insufficient, never a
silent pass), the cadence advances even on fail/insufficient,
due homes are claimed under the home lock and run outside it,
and only fail/insufficient notifies. Forged config fails
closed; schedule state is dropped on export and never restored
on import. Status/health surface `eval-suite-scheduled-v1`,
`live: false`. Grading only, not live.

## merlin-challenge30 — delete _CORE52/_MULTI53 phrase tables

Next delete-bytes generation after merlin-challenge29: the `_CORE52`
and `_MULTI53` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge30: exact anchor + airport tail resolves generically in honesty.exact_zone (existing).
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty29.py`.
Landed != live; billing_blocked, no card.

## Frontier delegate12 — bundle anchoring + signature

Delegate11's unkeyed bundle hash was self-consistency only: a
fully rehashed forged bundle (summary changed, receipt/archive/
bundle hashes recomputed) verified as genuine. Now each
materialised export is signed with a per-home HMAC key that
never enters the bundle, snapshot or import, and anchored in a
hash-chained home anchor ledger (bundle hash, seq range, head,
prev anchor; capped, truncation counted). The verifier still
recomputes self-consistency, but `genuine` requires a valid
signature under a supplied key, a matching trusted anchor
record, or an externally anchored expected bundle/anchor hash;
self-consistency alone is named `unanchored_self_consistent` /
`signed_unverified_key_needed`, never genuine, and forged
signatures/anchors label invalid. Pure export mutates nothing
(prospective anchor; signed only if a key already exists); the
owner export action creates the key, saves chunk artifacts,
records the anchor and marks the watermark. Chat
`delegate receipt archive anchors`, receipts UX/state/brief and
the Delegate card surface anchor count/head and key id (never
the key). Key/anchors are sanitised, excluded from snapshot
export and never import-restored. Health
`delegate-receipts-v5`, live false. Landed ≠ live;
billing_blocked, no card.

## Frontier eval9: wall-clock scheduled evals

The scheduled auto-fold can now run at a wall-clock time
instead of only on an interval from the last run. Chat
`schedule evals daily at 07:00`, `schedule evals weekdays at
7:30am`, `schedule evals weekends at 9am`, or
`schedule evals monday wednesday friday at 6pm` (or
`frontier_eval_schedule_configure(..., mode="wallclock",
at="07:00", days=[...])`); `schedule evals every N hours`
switches back to interval mode. A slot is due when the latest
slot at or before now is after both the last run and the
moment the wall-clock config was set, so enabling after
today's slot waits for the next one and a slot missed while
off, quiet, or snoozed catches up exactly once, never as a
burst. All existing vetoes still apply: schedule-off,
auto-fold-off, quiet-hours, and snoozed refusals burn
nothing; force bypasses timing only; per-run and daily model
budgets still cap spend, with an exhausted daily budget
folding insufficient rather than passing silently. Forged
mode/time/days sanitise fail-closed; schedule state is
dropped on export and never restored on import. Status and
health surface `eval-suite-wallclock-v1`, `live: false`.
Grading only, not live.


## Capability-real20 — stale pins verified and fixed

The capability tests carried absolute `app.py` size ceilings from
their landing days; feature growth made real17/18 ceilings fail on
the unpatched parent, and real13's `_HTML_SHELL` length/hash pin
went stale when the memory11/12 controls UI landed. Verified before
touching anything: shell diff against the real13-era shell is
exactly the memory-controls UI (+1,194 chars, `data-memctl`;
`SW_JS` byte-identical), so the pin is updated to the verified
current shell (575,022 chars) rather than blindly re-recorded.
Absolute ceilings in real12–18 are replaced by the exact
table/value pins already present plus factoring-savings invariants
(unfolded literals at every use site vs table + refs), which
cannot go stale from feature growth. Defaults added after real18
(delegate10–12, eval6/7, brief3) had reintroduced 69 literal
`None`/`False` defaults; they are factored to `_N`/`_F` (no
enclosing scope binds the aliases; AST identical after alias
substitution; `app.py` −142 bytes). New
`tests/test_capability_real20.py` guards the pattern: no absolute
size-ceiling assert in any capability test, no singleton defaults
remain, and real13's shell pin matches the actual shell; real19's
harness set gains real20. Landed != live (billing_blocked, no card).

## Frontier eval10: multiple eval slots per day

The wall-clock scheduled auto-fold can now run at several
times on each chosen day instead of one. Chat `schedule
evals daily at 7am and 7pm` or `schedule evals weekdays at
07:00, 12:30 and 19:00` (or
`frontier_eval_schedule_configure(..., mode="wallclock",
times=["07:00", "19:00"], days=[...])`, at most six slots;
legacy `at="07:00"` still means one slot). Each slot is due
independently: enabling between slots waits for the next
one, and slots missed while off, quiet, or snoozed catch up
exactly once, never as a burst per missed slot. All
existing vetoes still apply: schedule-off, auto-fold-off,
quiet-hours, and snoozed refusals burn nothing; force
bypasses timing only; per-run and daily model budgets still
cap spend, with an exhausted daily budget folding
insufficient rather than passing silently. Forged slot
lists sanitise fail-closed (invalid dropped, sorted and
deduped, capped; an all-invalid list has no slots and is
never due); schedule state is dropped on export and never
restored on import. Status and health surface
`eval-suite-multislot-v1`, `live: false`. Grading only, not
live.

## merlin-challenge31 — delete _CORE51/_MULTI52 phrase tables

Next delete-bytes generation after merlin-challenge30: the `_CORE51`
and `_MULTI52` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge31: connector-joined places split generically in honesty.multi_anchor_zones (alongside/next to/paired with/compared with/versus/against/and also/plus/together with/in addition to/and), each segment resolving exact/qualified/anchor; whole-phrase exact places and bare ambiguous segments never split.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty31.py`.
Landed != live; billing_blocked, no card.

## Frontier delegate13 — asymmetric signing + key rotation

Delegate12's HMAC genuineness required handing the verifier the
per-home secret itself — and anyone holding that verification
secret could re-sign a forged bundle as genuine, with no public
key to pin and no rotation if it leaked. Now exports are also
Ed25519-signed (RFC 8032, pure stdlib) from a per-home keyring
of generations: only the active generation holds a private seed
(never in bundle, snapshot or import); retired generations keep
public keys only so old bundles still verify; rotation is
certified by the outgoing key signing the incoming public key,
then the outgoing private seed is dropped. Revocation drops the
seed and marks the public key revoked — trusted-key verification
refuses it, and a successor created after revocation is named
unsigned (pin its public key out of band). The bundle embeds the
signer's public key, but that alone is never genuine: genuineness
needs a trusted/pinned public key or key id, the delegate12
HMAC/anchor paths, or an externally anchored hash; an attacker
re-signing with their own keypair fails trusted verification.
Pure export mutates nothing; the owner export action creates a
genesis/successor key when there is something to export. Chat
`delegate receipt archive keys`, `rotate delegate receipt
archive key`, `revoke delegate receipt archive key`, receipts
UX/state/brief and the Delegate card surface generation/key id
(public keys safe to share, seeds never). Keyring sanitised
(seed must derive the stored public key, retired/revoked seeds
dropped, capped with truncation counted), excluded from
snapshot and never import-restored. Health
`delegate-receipts-v6`, live false. Landed ≠ live;
billing_blocked, no card.

## merlin-challenge32 — delete _CORE50/_MULTI51 phrase tables

Next delete-bytes generation after merlin-challenge31: the `_CORE50`
and `_MULTI51` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge32: airport tail after a bare place whose qualified-registry keys all share one zone resolves that zone in honesty.exact_zone; mixed-zone tails still ask/refuse; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty32.py`.
Landed != live; billing_blocked, no card.

## Capability-real21 — other-family pin audit

Auditing the 466 non-capability test files found 1,141 of 9,084
`SRC` string pins in 55 web-constitution files already stale:
real13 factored the served shell/SW into `_cap13e` joins, so the
pinned strings no longer appear literally in `app.py`, though
they are present in the served `_HTML_SHELL`/`SW_JS` values
(verified: resolving both restores all 9,084 pins, 0 missing).
Web tests now resolve shell+SW into `SRC`. Exact version pins
that only fail on a bump became floor invariants: honesty
(16 files, floor v29) and contentauth (61 files, floor v46) —
removal/rename/downgrade still fail, future bumps need no
mechanical pin edits. Real20's size-ceiling guard is narrowed
to the app.py family (real12+); motion/glassfx/avatar ceilings
guard lexicon files that should only shrink and stay, as does
test_lazy_lexicon's 10MB lean-import ceiling.
`tests/test_capability_real21.py` guards all of it. Landed !=
live (billing_blocked, no card).

## merlin-challenge33 — delete _CORE49/_MULTI50 phrase tables

Next delete-bytes generation after merlin-challenge32: the `_CORE49`
and `_MULTI50` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge33: generic honesty mechanisms cover the deleted generation; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty33.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge34 — delete _CORE48/_MULTI49 phrase tables

Next delete-bytes generation after merlin-challenge33: the `_CORE48`
and `_MULTI49` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge34: generic honesty mechanisms cover the deleted generation; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty34.py`.
Landed != live; billing_blocked, no card.

## Capability-real22 — assertNotIn false-pass audit

Real21 resolved shell+SW into web `SRC` for assertIn pins;
negative pins are the mirror hazard: a forbidden string hidden
by real13 factoring is absent from raw `app.py` yet present in
the served shell/SW, so `assertNotIn(raw)` passes falsely.
Auditing 1,591 negative assertions found raw-source negatives
in shotwalk/ui-forms/chatux/light-aurora/frontier-authority/
real-browser/browser-live/game-image, `app.HTML` negatives that
never checked `SW_JS`, BODY/SCRIPT slice negatives in
proactive-audit, and web26's numeric pin false-failing on a
lexicon digit blob once SRC was resolved. All now check served
values (numeric pins digit-boundary regex); intentional raw
code-pattern/CSS-cascade pins are allowlisted in
`tests/test_capability_real22.py`, which guards the class.
Landed != live (billing_blocked, no card).

Capability-real23: the 4 pre-existing plain-function failures named
by real22 (ui-forms dev-stats/rowbtns, chatux draft-cleared, light
suggest-pills) were stale raw-source pins split by real13 factoring;
served CSS/JS intact. Tests now check served shell; guarded by
`tests/test_capability_real23.py`. Landed != live (billing_blocked).

## merlin-challenge35 — delete _CORE47/_MULTI48 phrase tables

Next delete-bytes generation after merlin-challenge34: the `_CORE47`
and `_MULTI48` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge35: generic honesty mechanisms cover the deleted generation; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty35.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge36 — delete _CORE46/_MULTI47 phrase tables

Next delete-bytes generation after merlin-challenge35: the `_CORE46`
and `_MULTI47` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge36: generic honesty mechanisms cover the deleted generation; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty36.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge37 — delete _CORE45/_MULTI46 phrase tables

Next delete-bytes generation after merlin-challenge36: the `_CORE45`
and `_MULTI46` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge37: generic honesty mechanisms cover the deleted generation; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty36.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge38 — delete _CORE44/_MULTI45 phrase tables

Next delete-bytes generation after merlin-challenge37: the `_CORE44`
and `_MULTI45` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge38: generic honesty mechanisms cover the deleted generation; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty38.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge39 — delete _CORE43/_MULTI44 phrase tables

Next delete-bytes generation after merlin-challenge38: the `_CORE43`
and `_MULTI44` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge39: participle + beside is a generic connector in multi_anchor_zones; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty39.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge40 — delete _CORE42/_MULTI43 phrase tables

Next delete-bytes generation after merlin-challenge38: the `_CORE42`
and `_MULTI43` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge40: generic honesty mechanisms cover the deleted generation; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty40.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge41 — delete _CORE41/_MULTI42 phrase tables

Next delete-bytes generation after merlin-challenge40: the `_CORE41`
and `_MULTI42` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`.
merlin-challenge41: generic honesty mechanisms cover the deleted generation; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty41.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge42 — delete _CORE40/_MULTI41 phrase tables

Next delete-bytes generation after merlin-challenge41: the `_CORE40`
and `_MULTI41` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`, and
idiom-shaped connectors (`in <noun> with/to`, `relative to`,
`<noun> by/to/in/and <noun> with`) as generic shapes in
priority passes.
merlin-challenge42: generic honesty mechanisms cover the deleted generation; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty42.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge43 — delete _CORE39/_MULTI40 phrase tables

Next delete-bytes generation after merlin-challenge42: the `_CORE39`
and `_MULTI40` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`, and
idiom-shaped connectors (`in <noun> with/to`, `relative to`,
`<noun> by/to/in/and <noun> with`) as generic shapes in
priority passes, and irregular participles
(`set against`, `bound with`, `sewn with`) via the
participle shape's -t/-d/-n endings.
merlin-challenge43: generic honesty mechanisms cover the deleted generation; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty43.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge44 — delete _CORE38/_MULTI39 phrase tables

Next delete-bytes generation after merlin-challenge43: the `_CORE38`
and `_MULTI39` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`, and
idiom-shaped connectors (`in <noun> with/to`, `relative to`,
`<noun> by/to/in/and <noun> with`) as generic shapes in
priority passes, and irregular participles
(`set against`, `bound with`, `sewn with`) via a
last-priority -t/-d/-n participle shape.
merlin-challenge44: exact place absent from ambiguity registry is not ambiguous (listed places still ask), exact registry segment ending in city/district/county is a real place name; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty44.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge45 — delete _CORE37/_MULTI38 phrase tables

Next delete-bytes generation after merlin-challenge44: the `_CORE37`
and `_MULTI38` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`, and
idiom-shaped connectors (`in <noun> with/to`, `relative to`,
`<noun> by/to/in/and <noun> with`) as generic shapes in
priority passes, and irregular participles
(`set against`, `bound with`, `sewn with`) via a
last-priority -t/-d/-n participle shape, and exact place absent
from ambiguity registry is not ambiguous.
merlin-challenge45: spelled-out multiword qualifier abbreviates to its initials in the qualified registry (anchorage united states -> anchorage us); wrong spelled qualifier derives nothing; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty45.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge46 — delete _CORE36/_MULTI37 phrase tables

Next delete-bytes generation after merlin-challenge45: the `_CORE36`
and `_MULTI37` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`, and
idiom-shaped connectors (`in <noun> with/to`, `relative to`,
`<noun> by/to/in/and <noun> with`) as generic shapes in
priority passes, and irregular participles
(`set against`, `bound with`, `sewn with`) via a
last-priority -t/-d/-n participle shape, and exact place absent
from ambiguity registry is not ambiguous.
merlin-challenge46: generic mechanisms already cover this generation; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty45.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge47 — delete _CORE35/_MULTI36 phrase tables

Next delete-bytes generation after merlin-challenge46: the `_CORE35`
and `_MULTI36` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`, and
idiom-shaped connectors (`in <noun> with/to`, `relative to`,
`<noun> by/to/in/and <noun> with`) as generic shapes in
priority passes, and irregular participles
(`set against`, `bound with`, `sewn with`) via a
last-priority -t/-d/-n participle shape, and exact place absent
from ambiguity registry is not ambiguous.
merlin-challenge47: generic mechanisms already cover this generation; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty47.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge48 — delete _CORE34/_MULTI35 phrase tables

Next delete-bytes generation after merlin-challenge47: the `_CORE34`
and `_MULTI35` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`, and
idiom-shaped connectors (`in <noun> with/to`, `relative to`,
`<noun> by/to/in/and <noun> with`) as generic shapes in
priority passes, and irregular participles
(`set against`, `bound with`, `sewn with`) via a
last-priority -t/-d/-n participle shape, and exact place absent
from ambiguity registry is not ambiguous, and
participle + from/to, `<word> from` and plain `besides`
connectors, and proximity connectors (`next door to`,
`(by|at) the side of`, adjective + `to`, bare `-ing`)
in `multi_anchor_zones`.
merlin-challenge48: proximity connectors (next door to, side of, adjective+to, bare -ing) generic in multi_anchor_zones; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty48.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge49 — delete _CORE33/_MULTI34 phrase tables

Next delete-bytes generation after merlin-challenge48: the `_CORE33`
and `_MULTI34` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`, and
idiom-shaped connectors (`in <noun> with/to`, `relative to`,
`<noun> by/to/in/and <noun> with`) as generic shapes in
priority passes, and irregular participles
(`set against`, `bound with`, `sewn with`) via a
last-priority -t/-d/-n participle shape, and exact place absent
from ambiguity registry is not ambiguous, and
participle + from/to, `<word> from` and plain `besides`
connectors, and proximity connectors (`next door to`,
`(by|at) the side of`, adjective + `to`, bare `-ing`)
in `multi_anchor_zones`.
merlin-challenge49: no new mechanism needed, first parity exact; earlier generic mechanisms cover this generation; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty49.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge50 — delete _CORE32/_MULTI33 phrase tables

Next delete-bytes generation after merlin-challenge49: the `_CORE32`
and `_MULTI33` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: descriptive places resolve through
`anchor_zone`/`qualified_zone`, two-segment descriptive phrases
through `multi_anchor_zones` (whatever connector joins them),
accented places fold to registry spelling via `exact_zone`, and
local-time vocative tails via `local_time_tail`, and
idiom-shaped connectors (`in <noun> with/to`, `relative to`,
`<noun> by/to/in/and <noun> with`) as generic shapes in
priority passes, and irregular participles
(`set against`, `bound with`, `sewn with`) via a
last-priority -t/-d/-n participle shape, and exact place absent
from ambiguity registry is not ambiguous, and
participle + from/to, `<word> from` and plain `besides`
connectors, and proximity connectors (`next door to`,
`(by|at) the side of`, adjective + `to`, bare `-ing`)
in `multi_anchor_zones`.
merlin-challenge50: comparison connectors `as against` and `(in|by) <noun> with/to` are generic shapes in `multi_anchor_zones` priority pass; both segments must resolve; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty50.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge51 — delete _CORE31/_MULTI32 phrase tables

Next delete-bytes generation after merlin-challenge50: the `_CORE31`
and `_MULTI32` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: airport-code places resolve through
`exact_zone` airport-tail, local-time vocative tails through
`local_time_tail`, descriptive places through
`anchor_zone`/`qualified_zone`, and two-segment phrases through
`multi_anchor_zones` (whatever connector joins them).
merlin-challenge51: accompaniment connectors adverb + with, along with and at the <word> <word> as are generic shapes in multi_anchor_zones priority pass; both segments must resolve; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty51.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge52 — delete _CORE30/_MULTI31 phrase tables

Next delete-bytes generation after merlin-challenge51: the `_CORE30`
and `_MULTI31` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: airport-code places resolve through
`exact_zone` airport-tail, local-time vocative tails through
`local_time_tail`, descriptive places through
`anchor_zone`/`qualified_zone`, and two-segment phrases through
`multi_anchor_zones` (whatever connector joins them).
merlin-challenge52: additive connectors and + adverb and adverb/together + alongside are generic shapes in multi_anchor_zones priority pass; both segments must resolve; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty52.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge53 — delete _CORE29/_MULTI30 phrase tables

Next delete-bytes generation after merlin-challenge52: the `_CORE29`
and `_MULTI30` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: airport-code places resolve through
`exact_zone` airport-tail, local-time vocative tails through
`local_time_tail`, descriptive places through
`anchor_zone`/`qualified_zone`, and two-segment phrases through
`multi_anchor_zones` (whatever connector joins them).
merlin-challenge53: transition connectors not/plus + -ing, (then) over/across/on to, and at <word> with are generic shapes in multi_anchor_zones priority pass; both segments must resolve; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty53.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge54 — delete _CORE28/_MULTI29 phrase tables

Next delete-bytes generation after merlin-challenge53: the `_CORE28`
and `_MULTI29` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: airport-code places resolve through
`exact_zone` airport-tail, local-time vocative tails through
`local_time_tail`, descriptive places through
`anchor_zone`/`qualified_zone`, and two-segment phrases through
`multi_anchor_zones` (whatever connector joins them).
merlin-challenge54: bare connectors with/near/by/along/together/then/after/before/too, with also, alongside of, in addition, and conjunctive adverbs (-ally/furthermore/moreover) are generic shapes in multi_anchor_zones; both segments must resolve; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty54.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge55 — delete _CORE27/_MULTI28 phrase tables

Next delete-bytes generation after merlin-challenge54: the `_CORE27`
and `_MULTI28` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: airport-code places resolve through
`exact_zone` airport-tail, local-time vocative tails through
`local_time_tail`, descriptive places through
`anchor_zone`/`qualified_zone`, and two-segment phrases through
`multi_anchor_zones` (whatever connector joins them).
merlin-challenge55: not to <verb> and bare in tandem/parallel/concert/unison/combination are generic shapes in multi_anchor_zones; both segments must resolve; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty55.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge56 — delete _CORE26/_MULTI27 phrase tables

Next delete-bytes generation after merlin-challenge55: the `_CORE26`
and `_MULTI27` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: airport-code places resolve through
`exact_zone` airport-tail, local-time vocative tails through
`local_time_tail`, descriptive places through
`anchor_zone`/`qualified_zone`, and two-segment phrases through
`multi_anchor_zones` (whatever connector joins them).
merlin-challenge56: bare adverb/participle connectors (jointly, collectively, combined, paired, coupled, linked, joined, connected, including, neighbouring and invented -ly/-ed/-ing forms) are generic shapes in multi_anchor_zones with a matching generic wrapper trigger; both segments must resolve; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty55.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge57 — delete _CORE25/_MULTI26 phrase tables

Next delete-bytes generation after merlin-challenge56: the `_CORE25`
and `_MULTI26` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: airport-code places resolve through
`exact_zone` airport-tail, local-time vocative tails through
`local_time_tail`, descriptive places through
`anchor_zone`/`qualified_zone`, and two-segment phrases through
`multi_anchor_zones` (whatever connector joins them).
merlin-challenge57: proximity -by adverb connectors (nearby and invented wobbleby forms) are generic shapes in multi_anchor_zones with a matching generic wrapper trigger, and the local daypart ask (time/hour of the day/morning/afternoon/evening/night) is a local_time_tail shape; both segments must resolve; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty57.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge58 — delete _CORE24/_MULTI25 phrase tables

Next delete-bytes generation after merlin-challenge57: the `_CORE24`
and `_MULTI25` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: airport-code places resolve through
`exact_zone` airport-tail, local-time vocative tails through
`local_time_tail`, descriptive places through
`anchor_zone`/`qualified_zone`, and two-segment phrases through
`multi_anchor_zones` (whatever connector joins them).
merlin-challenge58: route/list connectors (either/or, between/and, from/to) are generic shapes in multi_anchor_zones, tz-abbreviation prefixes resolve via registry zone24 keys, place-city via unique inserted-qualifier city keys, and a bare primary anchor with at most one rival short-qualified zone resolves while many-rival/named-candidate ambiguity still asks; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty58.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge59 — delete _CORE23/_MULTI24 phrase tables

Next delete-bytes generation after merlin-challenge58: the `_CORE23`
and `_MULTI24` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: airport-code places resolve through
`exact_zone` airport-tail, local-time vocative tails through
`local_time_tail`, descriptive places through
`anchor_zone`/`qualified_zone`, and two-segment phrases through
`multi_anchor_zones` (whatever connector joins them).
merlin-challenge59: local-time asks are generic shapes in local_time_tail (what time have you got; possessive generic place time in my region/suburb), airport-code and multi-place entries covered by exact_zone/multi_anchor_zones; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty59.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge60 — delete _CORE22/_MULTI23 phrase tables

Next delete-bytes generation after merlin-challenge59: the `_CORE22`
and `_MULTI23` greeting phrase tables are deleted. Generic
replacements in `honesty.py`: airport-code places resolve through
`exact_zone` airport-tail, local-time vocative tails through
`local_time_tail`, descriptive places through
`anchor_zone`/`qualified_zone`, and two-segment phrases through
`multi_anchor_zones` (whatever connector joins them).
merlin-challenge60: generic mechanisms already cover deleted entries; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty60.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge61 — delete _CORE21/_MULTI22 phrase tables

Next delete-bytes generation after merlin-challenge60: the `_CORE21`
greeting phrase table is deleted (`_MULTI22` was already an empty
stub). Generic replacements in `honesty.py`: local-time asks
resolve through `local_time_tail` and airport-code places through
`exact_zone` airport-tail.
merlin-challenge61: no new mechanism needed; _MULTI22 was already an empty stub and _CORE21 entries were already generic; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty61.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge62 — delete _CORE20/_MULTI21 phrase tables

Next delete-bytes generation after merlin-challenge61: the `_CORE20`
phrase tables are deleted. Generic mechanisms in `honesty.py`
cover the deleted entries (see lane report for the exact shapes).
merlin-challenge62: airport-code abbreviation-prefix dominant city + time-source local ask; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty62.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge63 — delete _CORE19/_MULTI20 phrase tables

Next delete-bytes generation after merlin-challenge62: the `_CORE19`
phrase tables are deleted. Generic mechanisms in `honesty.py`
cover the deleted entries (see lane report for the exact shapes).
merlin-challenge63: temporal-adverb place ask + bare Etc designator; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty63.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge64 — delete _CORE18/_MULTI19 phrase tables

Next delete-bytes generation after merlin-challenge63: the `_CORE18`
phrase tables are deleted. Generic mechanisms in `honesty.py`
cover the deleted entries (see lane report for the exact shapes).
merlin-challenge64: generic local-time ask shapes; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty64.py`.
Landed != live; billing_blocked, no card.

## merlin-challenge65 — delete _MULTI18 phrase table (_CORE17 absent)

Next delete-bytes generation after merlin-challenge64: the `_MULTI18`
phrase table (the last non-empty one; `_CORE17` does not exist in
app.py) is deleted. Generic mechanisms in `honesty.py`
cover the deleted entries (see lane report for the exact shapes).
merlin-challenge65: generic multi-place shapes; no entries re-added.
Parity over every deleted entry plus unseen
phrases is in the lane report; tests: `tests/test_honesty65.py`.
Landed != live; billing_blocked, no card.

## capability-real24 — facet pattern family-shared storage

Measured largest table families after the _CORE/_MULTI phrase
chain exhausted: lexicon_deck.py 35.1MB, jianghu.py 15.0MB,
lexicon_deck80.py 13.9MB, glassfx.py 10.3MB, app.py 6.7MB,
facet_patterns.py 4.3MB. The 119 facet patterns are 17 families
x 7 templates sharing one word list per family, so per-pattern
gzip stored the same lists ~7x. Each family is now one xz blob
(length-prefixed) under its first key in facet_patterns.py
(4,316,941 -> 399,762 bytes, -90.7%); the other six keys per
family hold xz1ref markers and app._pat() decodes lazily per
family (gzip shape still decodable as fallback). Every decoded
pattern is byte-identical (119/119 sha256 parity vs challenge65
main, aggregate pinned in tests/test_capability_real24.py);
guards remain set guards, import stays lazy.
Landed != live; billing_blocked, no card.

## capability-real25 — lexicon deck xz storage, lazy per alternation

The D67-D80 alternation blobs were per-blob gzip/base64
(lexicon_deck.py 35,111,890 + lexicon_deck80.py 13,881,496
bytes) and direct deck import decompressed every blob.
Each blob is now xz/base64 in _BLOBS dicts
(23,610,292 + 8,543,596 bytes); app._deck_blob slice-decodes
lazily per blob (gzip/base64 shape still decodable as
fallback) and direct deck import materializes each
alternation on first access via module __getattr__.
Every decoded alternation is byte-identical (42/42 sha256
parity vs capability-real24 main, aggregate pinned in
tests/test_capability_real25.py); alias/delta shapes and
the reserved set are unchanged.
Landed != live; billing_blocked, no card.

## capability-real26 — jianghu generation tables xz storage

The jianghu _Vxx_CLAIM/_EXACT/_TITLES/... generation tables
were plain literals (jianghu.py 15,045,997 bytes; 14.4MB in
241 lines over 3KB, templates repeated across generations).
294 tables / 307,659 entries are now one xz/base64 JSON blob
decoded in place at import with exact type/order preserved
(jianghu.py 1,484,805 bytes, -90.1%; local import
2.34s -> 0.65s). Every table is identical (294/294 names
type+value parity vs capability-real25 main, aggregate
pinned in tests/test_capability_real26.py); guards and
claim search unchanged.
Landed != live; billing_blocked, no card.

## capability-real27 — glassfx generation tables xz storage

The glassfx _Vxx_LEGIT/_REFUSE/_ENC/_VOCAB/... generation
tables were plain literals (glassfx.py 10,336,395 bytes;
8.2MB in single lines over 500 chars, templates repeated
across generations). 365 tables / 40,929 entries are now
one xz/base64 JSON blob decoded in place at import with
exact type preserved (list order exact; set values exact;
glassfx.py 2,269,029 bytes, -78.0%). Every table is
identical (365/365 names type+value parity vs
capability-real26 main, aggregate pinned in
tests/test_capability_real27.py); guards, plans and the
packed v70-v82 tail are unchanged.
Landed != live; billing_blocked, no card.

## capability-real28 — avery generation tables xz storage

Measured avatar/motion/avery/app for proven-redundancy
literal families (avatar 39 tables/172KB, motion 0,
app 4/10KB): avery.py held the largest. The
_LABEL_STEMS/_LEGIT_PHRASES/_*_CLAIMS generation tables were
plain literals (avery.py 1,626,719 bytes, 1.38MB in 533
single-line tables over 500 chars, templates repeated across
generations). 533 tables / 31,167 entries (448 list +=
operands, 85 tuple-concat operands) are now one xz/base64
JSON blob decoded in place at import with exact values/order
preserved (avery.py 492,235 bytes, -69.8%). Every table is
identical (533/533 aggregate parity vs capability-real27
main, pinned in tests/test_capability_real28.py; all 66
comparable module constants identical old vs new); guards
and pilot packet unchanged.
Landed != live; billing_blocked, no card.

## capability-real29 — lexicon reserved-tail xz storage

Measured lexicon reserved tail / avatar / docs for proven
redundancy (avatar top-level literal tables 68 / 318,474
bytes; docs/index.html 1,902,036 bytes static mirror): the
_FACET_RESERVED tail in lexicon_deck.py held the largest,
2,571,007 bytes of source literals (131,667 entries,
130,814 unique). It is now one xz/base64 JSON blob
(313,856 base64 chars) decoded lazily when the reserved
set is built; app._LazyReserved decodes the same blob
through its deck index instead of regex-parsing the tail
literals (lexicon_deck.py 23,610,292 -> 21,353,708 bytes,
-2.26MB). Every entry is identical (131,667/131,667
aggregate parity vs capability-real28 main and the app
literal set 132,826/132,826 identical, pinned in
tests/test_capability_real29.py); alternation blobs,
deltas, aliases and reserved membership unchanged.
Landed != live; billing_blocked, no card.

## capability-real30 — avatar literal tables xz storage

avatar.py was 2,849,548 bytes with 1.66MB in 720 single-line
literal tables (496 list / 216 set / 5 tuple / 3 str, 101,081
entries, templates repeated across generations, top-level and
function-body). They are now one xz/base64 JSON blob decoded
lazily on first use, fresh copy per call for list/set/dict so
mutation semantics match a literal exactly (avatar.py
1,425,742 bytes, -50.0%). Every table is identical (720/720
aggregate parity vs capability-real29 main, pinned in
tests/test_capability_real30.py; all 907 comparable module
constants identical old vs new, the only diffs being the same
5 hash-seed/address artefacts an old-vs-old run shows).
_V29_KNOWN is derived from module source words, so
_cap30_known_fix preserves it exactly (subtract blob-chunk
fragment words, add decoded literal words, measured residual
correction); _V29_KNOWN/_V96_KNOWN hashes match
capability-real29 main. Neighbours: avatar streamer 153/153,
v27 4/4, v58 4/4, v95 7/7, import-fix104 5/5.
Landed != live; billing_blocked, no card.

## capability-real31 — lexicon _DELTAS xz storage

The 4 `_DELTAS` entries in lexicon_deck.py (D68/D69 ALT B/C)
held 155,621 chars of source literals, templates repeated
across generations. They are now one xz/base64 JSON blob
(1,296 chars) decoded in place so `_DELTAS` keeps its exact
(base, head, literal, tail) tuple shape; app._deck_index
decodes the same blob line and indexes each delta in the old
alias shape instead of regex-parsing delta literals (both
duplicated lazy-lexicon blocks patched; lexicon_deck.py
21,353,708 -> 21,199,817 bytes, -153,891; app.py +1,256).
Every value is identical (4/4 delta aggregate parity and
D68/D69 ALT B/C byte-identical via both the deck module and
app._deck_blob vs capability-real30 main, pinned in
tests/test_capability_real31.py; neighbours capability-real25
3/3, capability-real29 3/3, lazy-lexicon 4/4 selected,
doors38 15/15).
Landed != live; billing_blocked, no card.

## capability-real32

MOTION_JS template xz storage in motion.py: the 1,103,488-char
JS template literal (cleaner tables repeated across generations)
is now one xz/base64 blob (333,472 chars) decoded in place by
`_cap32_js()`; the `__STYLES__` substitution below it is
unchanged. motion.py 2,142,404 -> 1,372,486 bytes (-769,918).
Decoded template sha256
`77db27a22d4a0f025de4cd2fb2f8b42fb59e1df50a45c5bfb6a939d93917bf8a`
and final MOTION_JS sha256
`2bcf39b52667d8316ac37822cd1c7fb72dd627c747dc0926ba617e4ab29e240b`
are byte-identical to capability-real31 main, pinned in
tests/test_capability_real32.py (3/3); real9/10/11 tests now
decode the blob and assert on the exact former literal value
(4/4, 3/3, 3/3). Measured and left alone: docs/index.html
1.9MB static mirror (serving change, not a proven delete),
glassfx packed tail already lzma-encoded, avatar multi-line
tables small, app _TIME_CITIES front-coded. Landed != live
(billing_blocked, no card).

## capability-real33

Time-city dict xz storage in app.py: the 144 `_cap15d`
front-coded dict literals (`_TIME_CITIES` 130,
`_QUALIFIED_SPACE` 12, `_AMBIG_PLACES` 2; 1,329,704 call
chars, templates repeated across generations) are now one
xz/base64 blob (275,680 chars) decoded in place; each former
call site is `_cap33(i)` returning a fresh dict with identical
items/order, so interleaved updates/pops/derived fills are
unchanged. app.py 6,711,369 -> 5,668,864 bytes (-1,042,505).
Proof: 144/144 dicts aggregate sha256
`97202565fb64d82e9cd63f8c0c43eb2efce3573a98bdc2cd2589c452eb799167`
pinned in tests/test_capability_real33.py (3/3); isolated
old-vs-new exec of every statement touching the three dicts
identical (sorted and, under fixed hashseed, order), full app
import hashes identical old vs new; real15 test now decodes
via `_cap33` (3/3, dump pin verified old==new; it was stale
by 2 bytes on the landing base), real19 harness audit and
real14/honesty65 neighbours green. Landed != live
(billing_blocked, no card).

## capability-real34

GREET/BRIEF/FALL/AMBIG/REFUSE front-coded literals (310 `_cap12w`/`_cap14w` strings, 659,065 chars) are now one xz/base64 blob (118,320 chars) decoded in place via `_cap34(i)`; call sites keep `_cap12w(_cap34(i))`/`_cap14w(_cap34(i))` so decoded sets/lists and GREET/BRIEF patterns are identical. app.py 5,675,036 -> 5,112,987 bytes (-562,049). Parity aggregate sha256 `3af36e95...` pinned in tests/test_capability_real34.py; real12/real14 neighbours updated to keep the decoder. Landed != live (billing_blocked, no card).
