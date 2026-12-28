import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

SOURCES = [
    {"id": "S1", "title": "The Killers official tour page",
     "url": "https://example.com/killers-tour", "publisher": "example.com",
     "date": "2026-12-01", "kind": "web",
     "text": ("The band announced a run of arena dates across North America "
              "for spring, with presale windows opening in stages and "
              "support acts rotating by city. Promoters said demand in "
              "the first markets exceeded the previous cycle, so extra "
              "nights were added in two cities.")},
    {"id": "S2", "title": "The Killers - Wikipedia",
     "url": "https://en.wikipedia.org/wiki/The_Killers",
     "publisher": "Wikipedia", "date": "", "kind": "encyclopedia",
     "text": ("The Killers are an American rock band formed in Las Vegas "
              "in 2001 by Brandon Flowers and Dave Keuning. Their live "
              "reputation rests on festival headline slots and a "
              "catalogue anchored by Hot Fuss and Sam's Town.")},
    {"id": "S3", "title": "Touring economics briefing",
     "url": "https://example.org/touring", "publisher": "example.org",
     "date": "2026-11-20", "kind": "news",
     "text": ("Arena tours in 2026 face higher freight and insurance "
              "costs, pushing promoters toward dynamic pricing and "
              "fewer, larger rooms. Some analysts argue fans are "
              "resisting top-end prices even as sellouts continue.")},
]

GOOD_REPORT = """# The Killers on the Road: What the Evidence Shows

## Executive summary
The picture is of a veteran arena act still able to expand a tour when early demand warrants it [S1], trading on a catalogue and headline reputation built over two decades [S2], in a market where costs are pushing promoters toward bigger rooms and sharper pricing [S3].

## Findings
- Demand, not nostalgia alone, is driving extra nights: added dates followed first-market sales [S1].
- The band's live draw is structural — formed in Las Vegas in 2001, they headline festivals on the strength of early albums [S2].
- The economics around them have tightened: freight and insurance inflation favours fewer, larger venues [S3].

## Evidence
Promoters explicitly linked the extra nights to demand exceeding the previous cycle [S1], while the reference record grounds the act's longevity in its 2001 formation and festival standing [S2]. The market briefing supplies the cost context [S3].

## Disagreements
Sellouts and price resistance coexist: promoters report expansion [S1] while analysts warn fans resist top-end prices [S3]. Both can be true if demand is concentrated in fewer cities.

## Gaps
No source here gives per-city grosses, setlist changes, or confirmed support acts for every date [S1][S3].

## Implications
Expect dynamic pricing and added nights only where early sales prove out; buyers should move on presales in proven markets [S1][S3].

## Follow-up questions
- Which cities got the added nights, and what were first-day sales?
- How do 2026 ticket prices compare with the previous cycle?

## Sources
- [S1] The Killers official tour page — https://example.com/killers-tour
- [S2] The Killers - Wikipedia — https://en.wikipedia.org/wiki/The_Killers
- [S3] Touring economics briefing — https://example.org/touring
"""

class ResearchSynthesis(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)

    def test_quality_gate_rejects_snippet_paste(self):
        paste = "# Topic\n\n## Findings\n" + "\n".join(
            f"- {s['text']}" for s in SOURCES)
        ok, reasons = app._research_quality(paste, SOURCES)
        self.assertFalse(ok)
        self.assertTrue(any("paste" in r or "verbatim" in r
                            for r in reasons), reasons)

    def test_quality_gate_accepts_synthesis(self):
        ok, reasons = app._research_quality(GOOD_REPORT, SOURCES)
        self.assertTrue(ok, reasons)

    def test_dedupe_and_rank_sources(self):
        rows = SOURCES + [dict(SOURCES[0]), dict(SOURCES[1], title="dup")]
        out = app._research_dedupe(rows)
        self.assertEqual(len(out), 3)
        self.assertEqual([r["id"] for r in out], ["S1", "S2", "S3"])

    def test_research_job_artifact_is_report_not_paste(self):
        orig_collect, orig_chat = app._research_collect, app.groq_chat
        app._research_collect = lambda topic: (list(SOURCES),
                                               ["web", "wikipedia", "news"])
        app.groq_chat = lambda me, msg, max_tokens=800: GOOD_REPORT
        try:
            d = app.chat("Research desk: document the Killers touring "
                         "activity, cite sources, highlight disagreements")
        finally:
            app._research_collect, app.groq_chat = orig_collect, orig_chat
        arts = d["state"]["artifacts"] if "state" in d else d.get("artifacts", [])
        # chat() shape: find artifact via job + home state
        job = d.get("job") or {}
        self.assertEqual(job.get("status"), "complete", d)
        self.assertIn("Executive summary", d["reply"])
        self.assertTrue(job.get("follow_up"), job)
        self.assertTrue(d.get("suggestions"), d)
        home = app.load_home()
        me = list(home["scopes"].values())[0]
        art = me["artifacts"][-1]
        self.assertIn("## Executive summary", art["content"])
        self.assertIn("[S1]", art["content"])
        self.assertNotIn(SOURCES[0]["text"][:120], art["content"])

    def test_paste_brain_reply_repaired_or_rejected(self):
        paste = "# Killers\n\n" + "\n".join(s["text"] for s in SOURCES)
        calls = []
        def fake(me, msg, max_tokens=800):
            calls.append(msg)
            return paste if len(calls) == 1 else GOOD_REPORT
        orig_collect, orig_chat = app._research_collect, app.groq_chat
        app._research_collect = lambda topic: (list(SOURCES), ["web"])
        app.groq_chat = fake
        try:
            d = app.chat("Research desk: the Killers touring")
        finally:
            app._research_collect, app.groq_chat = orig_collect, orig_chat
        self.assertGreaterEqual(len(calls), 2)  # repair retry happened
        home = app.load_home()
        me = list(home["scopes"].values())[0]
        self.assertIn("## Executive summary", me["artifacts"][-1]["content"])

    def test_health_marker(self):
        src = open(app.__file__).read()
        self.assertTrue('"research_synthesis":' in src)

if __name__ == "__main__":
    unittest.main()
