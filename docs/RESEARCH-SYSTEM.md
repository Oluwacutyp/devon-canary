# Research system

Complete research for real use cases — not a snippet paste and not
another feature. Say `research templates` or tap a template on Home.

## Workflows (9)

| Workflow | Use it for | Decision shape |
|---|---|---|
| 📈 Market & competitors | market size, rivals, pricing | competitor table, dated TAM, entry gap |
| 🛒 Product buying | phones, laptops, generators… | comparison table, total cost, clear pick |
| 🎓 Academic | literature, methods, effects | per-study evidence, citation-ready |
| 📰 News | what happened, what changed | dated timeline, single-source flags |
| 🔍 Company/person due diligence | hire/invest/partner checks | verified / alleged / unknown, public only |
| ✈️ Travel | routes, stays, entry rules | dated costs, official rules cited |
| 🌿 Health information | benefits, risks, safety | graded evidence, no diagnosis/dosage |
| 💻 Code/tech evaluation | frameworks, tools, models | version, benchmarks critiqued, license |
| 🇳🇬 Local Nigeria business | CAC, tax, local costs | official fees, naira break-even |

## Pipeline

1. **Intake** — workflow classified from your words; known slots
   (budget/place/year) extracted; a too-vague ask gets clarifying
   questions first instead of burning sources (`just run it` bypasses,
   assumptions then stated, never invented).
2. **Plan** — each workflow's plan + intake gaps printed in the report.
3. **Multi-source search** — web (DDG-lite + Bing), Google News
   (Nigeria edition for NG topics), Wikipedia full extracts, Hacker
   News, Crossref + OpenAlex (academic/health), GitHub (tech).
   Query expansion is per-workflow.
4. **Full-page fetch** — SSRF-guarded, redirect hops re-guarded,
   relevant passages extracted. Snippets are evidence, never output.
5. **Dedupe + source quality** — URL/title/near-duplicate-text dedupe;
   every source graded A–D (provenance, kind, recency, full-text depth).
6. **Brain synthesis** — structured report, inline `[S#]` citations,
   disagreements, gaps, workflow decision criteria, confidence labels.
7. **Quality gate** — verbatim 8-gram paste detector, citation validity,
   required sections; one repair retry. Gate failure = honest partial
   evidence brief, never dressed as a report.
8. **Evidence table + confidence** — deterministic bookkeeping appended:
   source/publisher/date/quality/kind table and a computed confidence
   score with named reasons.
9. **Saved library** — every run lands in Artifacts *and* the research
   library (topic, workflow, status, confidence, sources, follow-ups).

## Commands

- `research templates` · `my research library`
- `rerun my last research` / `rerun research: <topic>`
- `watch this research weekly` (daily/weekdays/weekly) ·
  `stop watching this research` — reruns on schedule as a job,
  fresh report + notification
- `export my last research` — report + evidence JSON artifact (Download .md)
- `share my last research` — copy-ready share packet with sources
- `add research follow-ups as tasks`
- `add research review to calendar tomorrow 9am`

API: `POST /api/research` with `action` in
`library|templates|export|share|watch|stop_watch|delete`,
`research_id` (`last` or id), `cadence`.

Health: general information only, not medical advice, no diagnosis or
personal dosage. Due diligence: public sources only, no private
personal data. Prices/fees are dated and sourced; verify before paying.
