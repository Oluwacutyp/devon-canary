# Mined repos (Lane E) — what earned, what was rejected

Original stdlib implementations in `mined.py`, wired into chat, the
browser page, the tool registry and `POST /api/mined`. Nothing vendored.
Licence is recorded as a fact per owner law, never a port blocker.
Shallow-inspected 2026-12-28 (HEADs in the lane report).

| Repo | Licence fact | Used (adapted) | Rejected / not ported, why |
|---|---|---|---|
| obra/superpowers | MIT | TDD failing-first, systematic-debugging + verification-before-completion as spec/QA gate rules; skill routing entries | Claude-Code plugin/hook machinery — Devon has her own runtime; copying skill bodies adds prompt bulk, not capability |
| affaan-m/ECC | MIT | Skill-catalog shape, context-budget + browser-qa + continuous-learning routing | 100+ skill pack + multi-harness installers — catalogue bloat; only patterns Devon can execute earn |
| firecrawl/firecrawl | AGPL-3.0 | scrape→clean markdown/metadata/links, map (links+sitemap), crawl (BFS depth/limit/robots), extract (JSON-LD/meta/headings) | Their API service, queue, Playwright fleet, cloud search/agent — Devon already has SSRF-guarded fetch + CDP browser lane; a second fleet is weight |
| n8n-io/n8n | Sustainable Use License; `.ee` = enterprise | Workflow nodes+connections, if true/false branches, filter/limit/aggregate/merge/set/http nodes, `{{ $json.field }}` expressions, per-node execution log, continue-on-fail | Visual canvas, 1500 integrations, credential vault, arbitrary code node — canvas is a product of its own; code node would bypass Devon's sandbox law |
| anthropics/skills | per-skill licences in repo | Agent Skills `SKILL.md` frontmatter spec: parse + validate (slug name, description says what + when) | Document-skill bodies (docx/pdf/pptx…) — Devon has artifact/media organs; vendoring scripts duplicates them |
| Graphify-Labs/graphify | Apache-2.0 + MIT | Knowledge graph over facts/notes/observations, every edge EXTRACTED vs INFERRED, path/explain/report | tree-sitter multi-language AST fleet + graph.html viewer — Devon graphs her own memory, not arbitrary codebases, in this lane |
| github/spec-kit | MIT | specify→clarify→plan→tasks→analyze stage gate with named missing pieces | CLI scaffolding/templates tree — gate logic earns, template files don't |
| garrytan/gstack | MIT | QA/review ship-no-ship gate (blockers + evidence required), office-hours routing | Bun skill-pack installer + host integrations — same reason as superpowers |
| thedotmack/claude-mem | Apache-2.0 | Observations, `<private>` stripped pre-storage, dedupe, progressive disclosure index→timeline→full | Bun worker, SQLite/FTS + embeddings, per-agent hooks — Devon home JSON is her store; hybrid search is a later rung |
| headroomlabs-ai/headroom | Apache-2.0 | Reversible context compression: repeated log/JSON crush, FATAL/ERROR lines byte-for-byte, CCR retrieve-by-id, user messages untouched by default | Rust core, Kompress model, proxy/wrap modes — model download + proxy are deployment weight on the Sprite |
| upstash/context7 | MIT | `use library /org/repo` + version parsing, candidate ranking, v2 context fetch (key from env/BYOK, never stored) | Their docs corpus/indexer + MCP server — Devon consumes the API shape, doesn't rebuild the corpus |
| browser-use/browser-harness | MIT | Fetch-first/escalate-on-shell law, accessibility-tree find (role+name→backendDOMNodeId→box centre), tab ownership (yours/person's/taken=off-limits) | Daemon, cloud browsers, captcha solver, recordings — lane-real-browser already owns CDP Chrome; these patterns improve it, a second daemon fights it |

## Surfaces

- Chat: `scrape <url>`, `map <url>`, `crawl <url>`, `extract <url>`,
  `docs … use library /org/repo`, `knowledge graph`.
- Browser page (`#/browser`): Scrape markdown / Map URLs / Crawl site
  buttons; JS-shell answers name real-browser escalation.
- API: `POST /api/browser` actions `scrape|map|crawl|extract`
  (`limit`, `depth`); `POST /api/mined` actions `sources`, `spec_gate`,
  `qa_gate`, `skill_route`, `skill_validate`, `compress`,
  `workflow_validate`, `workflow_run` (`save:true` persists),
  `observe`, `obs_search`, `obs_timeline`, `obs_get`, `graph`, `docs`.
- Brain tools: `scrape`, `map`, `docs`, `graph`, `spec_gate`,
  `compress`, `observe`.
- State: `observations[]` + `workflows[]` per user scope, surfaced in
  `/api/state`; scrape/crawl save artifacts + observations.

## Composition with lane-real-browser

This branch is on fresh main; the CDP Chrome organ (8f90e52) is not in
main yet. The seam is deliberate: scrape returns
`escalate_to_browser` + `browser_plan`, and `ax_find`/`box_center`/
`tab_decision` are the harness patterns the CDP lane should adopt for
element finding and tab safety when the coordinator merges both.
