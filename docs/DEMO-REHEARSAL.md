# Local demo rehearsal harness (reasonable2)

`python3 tools/demo_rehearsal.py --receipt /tmp/rehearsal.json`

Local only, no network/payment/deploy/post/submit. Validates the
60–90s storyboard timing (contiguous beats, say-line, expected
receipt, honesty line per beat), connector proof dry-run mocks
(GitHub/Groq/automation — brain Groq primary, live only on a
validated Groq receipt, never fallback; every mock labelled
`MOCK_NOT_PROOF`, `fresh:false`, `counts_as_proof:false`), and
operator `demo_ready` honesty via fake openers (402 billing, mock
health, stale stamp — all must stay `demo_ready:false`,
`live_proven:false`, zero stages).

A `rehearsal_pass` is NOT demo_ready and NOT live proof. Record,
post, or submit only after the live operator gate passes with
`demo_ready:true` on the pinned Sprite at exact main full-40
(see `docs/JUDGE-DEMO.md`). Landed ≠ live; while the Sprite
answers 402, that blocker is named, never dressed.
