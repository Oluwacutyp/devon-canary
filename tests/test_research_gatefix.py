"""Gate false positives (live 3f19584): small-model drafts rejected
for sentence-initial plain words (Because/Since/Although), natural
9-11 word runs, Title-Case plain phrases, and inference/meta units
in already-cited sections. Paste/fabrication must still fail."""
import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_research_synthesis import SOURCES, GOOD_REPORT
F = "- Demand, not nostalgia alone, is driving extra nights: added dates followed first-market sales [S1]."
IMP = "Expect dynamic pricing and added nights only where early sales prove out; buyers should move on presales in proven markets [S1][S3]."

class LegitSmallModelDrafts(unittest.TestCase):
    def check(self, report):
        ok, r = app._research_quality(report, SOURCES)
        self.assertTrue(ok, r)
    def test_plain_sentence_openers_and_phrases(self):
        for claim in [
            "- Because demand exceeded the previous cycle, extra nights were added in two cities [S1].",
            "- Since early demand was strong, extra nights were added in two cities [S1].",
            "- Although costs kept rising, demand stayed strong in early markets [S1][S3].",
            "- Until early sales proved out, no extra nights were added in any city [S1].",
            "- Looking ahead, promoters will add nights only where early sales prove out [S1].",
            "- Taken together, the sources show demand outpacing cost pressure [S1][S3].",
            "- Travel costs and freight inflation are pushing promoters to larger rooms [S1][S3].",
            "- The Key Findings point to demand driving extra nights in early markets [S1].",
            "- Dynamic Pricing is reshaping how promoters sell arena tickets this cycle [S1][S3].",
            "- Generators provide immediate power with fuel, but cash costs rise for each user [S1].",
            "- Households in rural areas weigh upfront installation costs against monthly fuel spending [S1].",
            "- Operating a generator through the morning costs more than charging batteries overnight [S1].",
            "- Non-solar households keep paying for fuel while prices keep rising [S1].",
            "- Training programs and trials lasting through the season show stronger outcomes for adults [S1].",
            "- Meta-analytic evidence shows a medium effect with mild side effects in trained adults [S1].",
            "- Mechanistic and hypertrophic effects appear in short-term training programs [S1].",
            "- Adverse effects were mild, and maximal strength compared to placebo rose in pre-trained adults [S1].",
            "- A well-designed system treats design and cost as a key factor for households [S1].",
        ]:
            self.check(GOOD_REPORT.replace(F, claim))
    def test_natural_short_run_is_not_paste(self):
        # 11-word run of mostly common words, cited: synthesis, not paste
        self.check(GOOD_REPORT.replace(F,
            "- Promoters said demand in the first markets exceeded the previous cycle [S1]."))
    def test_inference_and_meta_units_in_cited_sections(self):
        self.check(GOOD_REPORT.replace(IMP, IMP +
            "\n\nFor buyers, the practical lesson is to watch presale windows closely and be ready to act quickly when a proven market opens, rather than waiting for general sale."))
        self.check(GOOD_REPORT.replace(
            "No source here gives per-city grosses, setlist changes, or confirmed support acts for every date [S1][S3].",
            "No source here gives per-city grosses, setlist changes, or confirmed support acts for every date [S1][S3].\n\nNone of the sources breaks sales down city by city, so the city-level picture remains unclear from this evidence alone."))
    def test_cited_paragraph_covers_its_sentences(self):
        old = ("The picture is of a veteran arena act still able to expand a tour when early demand warrants it [S1], "
               "trading on a catalogue and headline reputation built over two decades [S2], in a market where costs are "
               "pushing promoters toward bigger rooms and sharper pricing [S3].")
        self.check(GOOD_REPORT.replace(old,
            "The act can still expand a tour when early demand warrants it. "
            "Its catalogue and headline reputation were built over two decades. "
            "Costs are pushing promoters toward bigger rooms and sharper pricing [S1][S2][S3]."))

class StillRejected(unittest.TestCase):
    def check_bad(self, report):
        ok, r = app._research_quality(report, SOURCES)
        self.assertFalse(ok, r)
    def test_paste_and_segmented_still_fail(self):
        self.check_bad(GOOD_REPORT.replace(F,
            "- The band announced a run of arena dates across North America for spring, with presale windows opening in stages and support acts rotating by city [S1]."))
        self.check_bad(GOOD_REPORT.replace(F,
            "- Promoters really said demand in first markets clearly exceeded previous cycle so extra nights were added [S1]."))
    def test_fabrication_and_uncited_still_fail(self):
        for claim in [
            "- Fans praised zorblax arena after early sales [S1].",
            "- Demand is driving nights at Zorblax Arena this spring [S1].",
            "- Extra nights were added after demand rose in 500 cities [S1].",
        ]:
            self.check_bad(GOOD_REPORT.replace(F, claim))
        # findings stays strict: long uncited bullet fails
        self.check_bad(GOOD_REPORT.replace(F,
            "- Demand is driving extra nights in proven markets and buyers are moving quickly on presales everywhere this cycle."))
        # gaps with no citation at all fails at section level
        self.check_bad(GOOD_REPORT.replace(
            "No source here gives per-city grosses, setlist changes, or confirmed support acts for every date [S1][S3].",
            "No source here gives per-city grosses, setlist changes, or confirmed support acts for every date."))

class TargetedRepair(unittest.TestCase):
    def test_repair_prompt_names_fixes(self):
        bad = GOOD_REPORT.replace(F,
            "- Demand is driving extra nights in proven markets and buyers are moving quickly on presales everywhere this cycle.")
        calls = []
        orig = app.groq_chat
        def fake(me, msg, max_tokens=800):
            calls.append(msg)
            return bad if len(calls) == 1 else GOOD_REPORT
        app.groq_chat = fake
        try:
            report, ok, reasons = app._research_synthesize(
                {}, "Killers touring", list(SOURCES))
        finally:
            app.groq_chat = orig
        self.assertTrue(ok, reasons)
        self.assertIn("REPAIR THIS DRAFT", calls[1])
        self.assertIn("uncited", calls[1].lower())
        # targeted: tells the model exactly how to fix, with sources
        self.assertIn("add the matching [S#]", calls[1])
        self.assertIn("presale", calls[1])  # source snippet for cite choice
    def test_health_v10(self):
        self.assertTrue("quality-gate-v10" in open(app.__file__).read())

if __name__ == "__main__":
    unittest.main()
